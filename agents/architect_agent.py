from __future__ import annotations

from typing import Any

from engine.llm_client import GeminiClient
from logging_trace.tracer import Tracer
from models.schemas import CandidateArchitecture, DiagnosticReport, EvaluationResult
from prompts.tree_of_thoughts import (
    STRATEGY_DESCRIPTIONS,
    TOT_BACKTRACK_USER_PROMPT,
    TOT_GENERATOR_SYSTEM_PROMPT,
    TOT_GENERATOR_USER_PROMPT,
)


class ArchitectAgent:
    def __init__(self, llm_client: GeminiClient, tracer: Tracer) -> None:
        self.llm_client = llm_client
        self.tracer = tracer

    def generate(
        self,
        diagnostic_report: DiagnosticReport,
        strategy: str,
        constraints: dict[str, Any],
    ) -> CandidateArchitecture:
        user_prompt = TOT_GENERATOR_USER_PROMPT.format(
            strategy=strategy,
            strategy_description=STRATEGY_DESCRIPTIONS[strategy],
            diagnostic_report=diagnostic_report.model_dump_json(indent=2, by_alias=True),
            max_latency_ms=self._constraint_value(constraints, 'max_latency_ms', 'MaxLatencyMs', 500),
            consistency_requirement=self._constraint_value(
                constraints,
                'consistency_requirement',
                'ConsistencyRequirement',
                'eventual',
            ),
            team_size=self._constraint_value(constraints, 'team_size', 'TeamSize', 0),
        )
        response = self.llm_client.chat(TOT_GENERATOR_SYSTEM_PROMPT, user_prompt)
        architecture = self.llm_client.parse_json_response(response, CandidateArchitecture)
        self.tracer.log(
            phase='generation',
            agent='architect_agent',
            action='llm_call',
            prompt_sent=user_prompt,
            response_received=response,
            branch_id=strategy,
        )
        return architecture

    def refine(
        self,
        rejected: CandidateArchitecture,
        evaluation: EvaluationResult,
        failure_reasons: str,
    ) -> CandidateArchitecture:
        user_prompt = TOT_BACKTRACK_USER_PROMPT.format(
            rejected_architecture=rejected.model_dump_json(indent=2, by_alias=True),
            critic_evaluation=evaluation.model_dump_json(indent=2, by_alias=True),
            failure_reasons=failure_reasons,
        )
        response = self.llm_client.chat(TOT_GENERATOR_SYSTEM_PROMPT, user_prompt)
        architecture = self.llm_client.parse_json_response(response, CandidateArchitecture)
        self.tracer.log(
            phase='generation',
            agent='architect_agent',
            action='backtrack',
            prompt_sent=user_prompt,
            response_received=response,
            branch_id=rejected.strategy_used,
        )
        return architecture

    @staticmethod
    def _constraint_value(constraints: dict[str, Any], snake_key: str, camel_key: str, default: Any) -> Any:
        if snake_key in constraints:
            return constraints[snake_key]
        if camel_key in constraints:
            return constraints[camel_key]
        return default
