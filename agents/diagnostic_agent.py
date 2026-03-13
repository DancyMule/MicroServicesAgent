from __future__ import annotations

from engine.llm_client import GeminiClient
from logging_trace.tracer import Tracer
from models.schemas import DiagnosticReport, MonolithDescription
from prompts.zero_shot_cot import DIAGNOSTIC_SYSTEM_PROMPT, DIAGNOSTIC_USER_PROMPT


class DiagnosticAgent:
    def __init__(self, llm_client: GeminiClient, tracer: Tracer) -> None:
        self.llm_client = llm_client
        self.tracer = tracer

    def analyze(self, monolith: MonolithDescription) -> DiagnosticReport:
        user_prompt = DIAGNOSTIC_USER_PROMPT.format(
            monolith_description=monolith.model_dump_json(indent=2, by_alias=True)
        )
        response = self.llm_client.chat(DIAGNOSTIC_SYSTEM_PROMPT, user_prompt)
        report = self.llm_client.parse_json_response(response, DiagnosticReport)
        self.tracer.log(
            phase='diagnostic',
            agent='diagnostic_agent',
            action='llm_call',
            prompt_sent=user_prompt,
            response_received=response,
        )
        return report
