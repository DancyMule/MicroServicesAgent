from __future__ import annotations

import logging
from typing import Any

from config import Settings, get_settings
from engine.llm_client import GeminiClient
from logging_trace.tracer import Tracer
from models.schemas import CandidateArchitecture, DiagnosticReport, EvaluationResult
from prompts.tree_of_thoughts import (
    STRATEGY_DESCRIPTIONS,
    TOT_BACKTRACK_USER_PROMPT,
    TOT_CRITIC_SYSTEM_PROMPT,
    TOT_CRITIC_USER_PROMPT,
    TOT_GENERATOR_SYSTEM_PROMPT,
    TOT_GENERATOR_USER_PROMPT,
)

logger = logging.getLogger(__name__)


class TreeOfThoughtsSearch:
    def __init__(self, llm_client: GeminiClient, settings: Settings | None = None, tracer: Tracer | None = None) -> None:
        self.llm_client = llm_client
        self.settings = settings or get_settings()
        self.tracer = tracer or Tracer()

    def search(
        self,
        diagnostic_report: DiagnosticReport,
        constraints: dict[str, Any],
    ) -> tuple[CandidateArchitecture, EvaluationResult, list[dict[str, Any]]]:
        history: list[dict[str, Any]] = []
        evaluated_branches: list[dict[str, Any]] = []

        self.tracer.trace(
            "tot_search_started",
            constraints=constraints,
            decomposition_difficulty=diagnostic_report.decomposition_difficulty,
        )

        for strategy in ["domain", "database", "team"]:
            candidate = self._generate_candidate(strategy, diagnostic_report, constraints)
            evaluation = self._evaluate_candidate(candidate, diagnostic_report, constraints)
            overall_score = self._compute_overall_score(evaluation)
            evaluation = evaluation.model_copy(update={"overall_score": overall_score})

            branch = {
                "strategy": strategy,
                "candidate": candidate,
                "evaluation": evaluation,
                "status": "pending",
                "reason": "Initial evaluation completed.",
            }
            evaluated_branches.append(branch)

            logger.debug(
                "Generated and evaluated candidate strategy=%s overall_score=%.2f passes_hard_constraints=%s",
                strategy,
                overall_score,
                evaluation.passes_hard_constraints,
            )
            self.tracer.trace(
                "candidate_evaluated",
                strategy=strategy,
                overall_score=overall_score,
                passes_hard_constraints=evaluation.passes_hard_constraints,
                recommendation=evaluation.recommendation,
            )

        kept_branches: list[dict[str, Any]] = []
        rejected_branches: list[dict[str, Any]] = []
        for branch in evaluated_branches:
            evaluation = branch["evaluation"]
            if evaluation.passes_hard_constraints:
                branch["status"] = "kept"
                branch["reason"] = "Passed hard constraints."
                kept_branches.append(branch)
            else:
                violations = "; ".join(evaluation.hard_constraint_violations) or "Unknown hard constraint violation."
                branch["status"] = "discarded"
                branch["reason"] = violations
                rejected_branches.append(branch)
                logger.debug("Discarded candidate strategy=%s reason=%s", branch["strategy"], violations)
                self.tracer.trace("candidate_discarded", strategy=branch["strategy"], reason=violations)

            history.append(self._serialize_branch(branch))

        need_backtrack = not kept_branches or all(
            branch["evaluation"].overall_score < 5.0 for branch in kept_branches
        )

        if need_backtrack:
            pool = rejected_branches or kept_branches or evaluated_branches
            current_best = max(pool, key=lambda item: item["evaluation"].overall_score)
            self.tracer.trace(
                "backtracking_started",
                strategy=current_best["strategy"],
                score=current_best["evaluation"].overall_score,
            )

            for iteration in range(1, self.settings.TOT_MAX_DEPTH + 1):
                refined_candidate = self._backtrack_candidate(
                    current_best["candidate"],
                    current_best["evaluation"],
                    current_best["strategy"],
                )
                refined_evaluation = self._evaluate_candidate(refined_candidate, diagnostic_report, constraints)
                overall_score = self._compute_overall_score(refined_evaluation)
                refined_evaluation = refined_evaluation.model_copy(update={"overall_score": overall_score})

                refined_branch = {
                    "strategy": current_best["strategy"],
                    "candidate": refined_candidate,
                    "evaluation": refined_evaluation,
                    "status": "backtracked",
                    "reason": f"Backtracking iteration {iteration}.",
                }
                evaluated_branches.append(refined_branch)
                history.append(self._serialize_branch(refined_branch))

                logger.debug(
                    "Backtracking iteration=%s strategy=%s overall_score=%.2f passes_hard_constraints=%s",
                    iteration,
                    current_best["strategy"],
                    overall_score,
                    refined_evaluation.passes_hard_constraints,
                )
                self.tracer.trace(
                    "candidate_backtracked",
                    iteration=iteration,
                    strategy=current_best["strategy"],
                    overall_score=overall_score,
                    passes_hard_constraints=refined_evaluation.passes_hard_constraints,
                )

                if refined_evaluation.passes_hard_constraints:
                    kept_branches.append(refined_branch)

                if refined_evaluation.passes_hard_constraints and refined_evaluation.overall_score >= 5.0:
                    current_best = refined_branch
                    break

                if refined_evaluation.overall_score > current_best["evaluation"].overall_score:
                    current_best = refined_branch

        eligible_branches = [
            branch
            for branch in evaluated_branches
            if branch["evaluation"].passes_hard_constraints and branch["evaluation"].overall_score >= 5.0
        ]
        if not eligible_branches:
            eligible_branches = [branch for branch in evaluated_branches if branch["evaluation"].passes_hard_constraints]
        if not eligible_branches:
            raise RuntimeError("TreeOfThoughtsSearch could not produce a candidate that satisfies hard constraints.")

        winner = max(eligible_branches, key=lambda item: item["evaluation"].overall_score)
        winner["status"] = "selected"
        winner["reason"] = "Highest overall score among candidates that passed hard constraints."
        history.append(self._serialize_branch(winner))

        logger.debug(
            "Selected candidate strategy=%s overall_score=%.2f recommendation=%s",
            winner["strategy"],
            winner["evaluation"].overall_score,
            winner["evaluation"].recommendation,
        )
        self.tracer.trace(
            "candidate_selected",
            strategy=winner["strategy"],
            overall_score=winner["evaluation"].overall_score,
            recommendation=winner["evaluation"].recommendation,
        )

        return winner["candidate"], winner["evaluation"], history

    def _generate_candidate(
        self,
        strategy: str,
        diagnostic_report: DiagnosticReport,
        constraints: dict[str, Any],
    ) -> CandidateArchitecture:
        logger.debug("Generating candidate for strategy=%s", strategy)
        self.tracer.trace("candidate_generation_started", strategy=strategy)
        prompt = TOT_GENERATOR_USER_PROMPT.format(
            strategy=strategy,
            strategy_description=STRATEGY_DESCRIPTIONS[strategy],
            diagnostic_report=diagnostic_report.model_dump_json(indent=2, by_alias=True),
            max_latency_ms=self._constraint_value(constraints, "max_latency_ms", self.settings.MAX_LATENCY_MS, "MaxLatencyMs"),
            consistency_requirement=self._constraint_value(
                constraints,
                "consistency_requirement",
                self.settings.CONSISTENCY_REQUIREMENT,
                "ConsistencyRequirement",
            ),
            team_size=self._constraint_value(constraints, "team_size", 0, "TeamSize"),
        )
        response = self.llm_client.chat(TOT_GENERATOR_SYSTEM_PROMPT, prompt)
        candidate = self.llm_client.parse_json_response(response, CandidateArchitecture)
        self.tracer.trace(
            "candidate_generation_completed",
            strategy=strategy,
            service_count=len(candidate.services),
        )
        return candidate

    def _evaluate_candidate(
        self,
        candidate: CandidateArchitecture,
        diagnostic_report: DiagnosticReport,
        constraints: dict[str, Any],
    ) -> EvaluationResult:
        prompt = TOT_CRITIC_USER_PROMPT.format(
            diagnostic_report=diagnostic_report.model_dump_json(indent=2, by_alias=True),
            candidate_architecture=candidate.model_dump_json(indent=2, by_alias=True),
            max_latency_ms=self._constraint_value(constraints, "max_latency_ms", self.settings.MAX_LATENCY_MS, "MaxLatencyMs"),
            consistency_requirement=self._constraint_value(
                constraints,
                "consistency_requirement",
                self.settings.CONSISTENCY_REQUIREMENT,
                "ConsistencyRequirement",
            ),
            max_team_per_service=self._constraint_value(constraints, "max_team_per_service", 0, "MaxTeamPerService"),
        )
        response = self.llm_client.chat(TOT_CRITIC_SYSTEM_PROMPT, prompt)
        return self.llm_client.parse_json_response(response, EvaluationResult)

    def _backtrack_candidate(
        self,
        candidate: CandidateArchitecture,
        evaluation: EvaluationResult,
        strategy: str,
    ) -> CandidateArchitecture:
        failure_reasons = evaluation.hard_constraint_violations or evaluation.improvement_suggestions
        prompt = TOT_BACKTRACK_USER_PROMPT.format(
            rejected_architecture=candidate.model_dump_json(indent=2, by_alias=True),
            critic_evaluation=evaluation.model_dump_json(indent=2, by_alias=True),
            failure_reasons="\n".join(f"- {reason}" for reason in failure_reasons),
        )
        response = self.llm_client.chat(TOT_GENERATOR_SYSTEM_PROMPT, prompt)
        revised = self.llm_client.parse_json_response(response, CandidateArchitecture)
        logger.debug("Generated backtracked candidate for strategy=%s", strategy)
        return revised

    @staticmethod
    def _compute_overall_score(evaluation: EvaluationResult) -> float:
        scores = evaluation.scores
        values = [
            scores.domain_cohesion.score,
            scores.data_independence.score,
            scores.coupling.score,
            scores.operational_feasibility.score,
            scores.migration_safety.score,
        ]
        return round(sum(values) / len(values), 2)

    @staticmethod
    def _constraint_value(
        constraints: dict[str, Any],
        snake_key: str,
        default: Any,
        camel_key: str | None = None,
    ) -> Any:
        if snake_key in constraints:
            return constraints[snake_key]
        if camel_key and camel_key in constraints:
            return constraints[camel_key]
        return default

    @staticmethod
    def _serialize_branch(branch: dict[str, Any]) -> dict[str, Any]:
        candidate = branch["candidate"]
        evaluation = branch["evaluation"]
        return {
            "strategy": branch["strategy"],
            "candidate": candidate.model_dump(by_alias=True),
            "evaluation": evaluation.model_dump(by_alias=True),
            "status": branch["status"],
            "reason": branch["reason"],
        }
