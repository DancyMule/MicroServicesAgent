from __future__ import annotations

import json
from typing import Any

from engine.llm_client import GeminiClient
from logging_trace.tracer import Tracer
from models.schemas import CandidateArchitecture, DiagnosticReport, MigrationPlan
from prompts.few_shot_cot import (
    MIGRATION_FEW_SHOT_EXAMPLES,
    MIGRATION_SYSTEM_PROMPT,
    MIGRATION_USER_PROMPT,
)


class MigrationPlannerAgent:
    def __init__(self, llm_client: GeminiClient, tracer: Tracer) -> None:
        self.llm_client = llm_client
        self.tracer = tracer

    def plan(
        self,
        diagnostic_report: DiagnosticReport,
        architecture: CandidateArchitecture,
        constraints: dict[str, Any],
    ) -> MigrationPlan:
        user_prompt = MIGRATION_FEW_SHOT_EXAMPLES + '\n\n' + MIGRATION_USER_PROMPT.format(
            diagnostic_report=diagnostic_report.model_dump_json(indent=2, by_alias=True),
            selected_architecture=architecture.model_dump_json(indent=2, by_alias=True),
            constraints=self._serialize_constraints(constraints),
        )
        response = self.llm_client.chat(MIGRATION_SYSTEM_PROMPT, user_prompt)
        plan = self.llm_client.parse_json_response(response, MigrationPlan)
        self.tracer.log(
            phase='migration',
            agent='migration_planner_agent',
            action='llm_call',
            prompt_sent=user_prompt,
            response_received=response,
            branch_id=architecture.strategy_used,
        )
        return plan

    @staticmethod
    def _serialize_constraints(constraints: dict[str, Any]) -> str:
        normalized = {
            'max_latency_ms': constraints.get('max_latency_ms', constraints.get('MaxLatencyMs', 500)),
            'consistency_requirement': constraints.get(
                'consistency_requirement',
                constraints.get('ConsistencyRequirement', 'eventual'),
            ),
            'team_size': constraints.get('team_size', constraints.get('TeamSize', 0)),
            'max_team_per_service': constraints.get(
                'max_team_per_service',
                constraints.get('MaxTeamPerService', 0),
            ),
        }
        return json.dumps(normalized, ensure_ascii=False, indent=2)
