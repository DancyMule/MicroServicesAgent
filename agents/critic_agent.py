from __future__ import annotations

from typing import Any

from engine.llm_client import GeminiClient
from logging_trace.tracer import Tracer
from models.schemas import CandidateArchitecture, DiagnosticReport, EvaluationResult
from prompts.tree_of_thoughts import TOT_CRITIC_SYSTEM_PROMPT, TOT_CRITIC_USER_PROMPT


class CriticAgent:
    def __init__(self, llm_client: GeminiClient, tracer: Tracer) -> None:
        self.llm_client = llm_client
        self.tracer = tracer

    def evaluate(
        self,
        candidate: CandidateArchitecture,
        diagnostic_report: DiagnosticReport,
        constraints: dict[str, Any],
    ) -> EvaluationResult:
        user_prompt = TOT_CRITIC_USER_PROMPT.format(
            diagnostic_report=diagnostic_report.model_dump_json(indent=2, by_alias=True),
            candidate_architecture=candidate.model_dump_json(indent=2, by_alias=True),
            max_latency_ms=self._constraint_value(constraints, 'max_latency_ms', 'MaxLatencyMs', 500),
            consistency_requirement=self._constraint_value(
                constraints,
                'consistency_requirement',
                'ConsistencyRequirement',
                'eventual',
            ),
            max_team_per_service=self._constraint_value(
                constraints,
                'max_team_per_service',
                'MaxTeamPerService',
                0,
            ),
        )
        response = self.llm_client.chat(TOT_CRITIC_SYSTEM_PROMPT, user_prompt)
        evaluation = self.llm_client.parse_json_response(response, EvaluationResult)
        overall_score = self._compute_overall_score(evaluation)
        if evaluation.overall_score != overall_score:
            evaluation = evaluation.model_copy(update={'overall_score': overall_score})

        self.tracer.log(
            phase='evaluation',
            agent='critic_agent',
            action='llm_call',
            prompt_sent=user_prompt,
            response_received=response,
            branch_id=candidate.strategy_used,
            decision=evaluation.recommendation.lower(),
            decision_reason='; '.join(evaluation.hard_constraint_violations) if evaluation.hard_constraint_violations else None,
            scores={'overall_score': evaluation.overall_score},
        )
        return evaluation

    @staticmethod
    def _compute_overall_score(evaluation: EvaluationResult) -> float:
        values = [
            evaluation.scores.domain_cohesion.score,
            evaluation.scores.data_independence.score,
            evaluation.scores.coupling.score,
            evaluation.scores.operational_feasibility.score,
            evaluation.scores.migration_safety.score,
        ]
        return round(sum(values) / len(values), 2)

    @staticmethod
    def _constraint_value(constraints: dict[str, Any], snake_key: str, camel_key: str, default: Any) -> Any:
        if snake_key in constraints:
            return constraints[snake_key]
        if camel_key in constraints:
            return constraints[camel_key]
        return default
