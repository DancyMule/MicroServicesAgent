from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Any

from rich.console import Console
from rich.logging import RichHandler
from rich.tree import Tree

from config import get_settings


class Tracer:
    _instance: Tracer | None = None
    _instance_lock: Lock = Lock()

    def __new__(cls) -> Tracer:
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self) -> None:
        if getattr(self, '_initialized', False):
            return

        self.settings = get_settings()
        self.console = Console()
        self._entries: list[dict[str, Any]] = []
        self._write_lock = Lock()

        output_dir = Path('output')
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
        self.trace_file = output_dir / f'trace_{timestamp}.jsonl'

        self._logger = logging.getLogger('microservicesagent.tracer')
        self._configure_console_logging()
        self._initialized = True

    def log(
        self,
        phase: str,
        agent: str,
        action: str,
        prompt_sent: str,
        response_received: str,
        branch_id: str | None = None,
        decision: str | None = None,
        decision_reason: str | None = None,
        scores: dict[str, Any] | None = None,
    ) -> None:
        entry = {
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'phase': phase,
            'agent': agent,
            'action': action,
            'prompt_sent': prompt_sent,
            'response_received': response_received,
            'branch_id': branch_id,
            'decision': decision,
            'decision_reason': decision_reason,
            'scores': scores,
        }

        with self._write_lock:
            self._entries.append(entry)
            with self.trace_file.open('a', encoding='utf-8') as handle:
                handle.write(json.dumps(entry, ensure_ascii=False) + '\n')

        self._logger.log(
            self._resolve_log_level(),
            'trace phase=%s agent=%s action=%s branch_id=%s decision=%s reason=%s',
            phase,
            agent,
            action,
            branch_id,
            decision,
            decision_reason,
        )

    def trace(self, event: str, **payload: Any) -> None:
        self.log(
            phase='system',
            agent='tot_search',
            action=event,
            prompt_sent='',
            response_received=json.dumps(payload, ensure_ascii=False, default=str),
            branch_id=str(payload.get('strategy') or payload.get('branch_id') or '') or None,
            decision=str(payload.get('recommendation') or payload.get('status') or '') or None,
            decision_reason=str(payload.get('reason') or payload.get('passes_hard_constraints') or '') or None,
            scores=self._extract_scores(payload),
        )

    def get_all_entries(self) -> list[dict[str, Any]]:
        return list(self._entries)

    def print_tree_summary(self) -> None:
        tree = Tree('Tree of Thoughts - Exploracion de Arquitecturas')
        grouped: dict[str, list[dict[str, Any]]] = {}

        for entry in self._entries:
            branch_id = entry.get('branch_id')
            if not branch_id:
                continue
            grouped.setdefault(branch_id, []).append(entry)

        for branch_id, entries in grouped.items():
            branch_label = self._format_branch_label(branch_id)
            main_entry = self._pick_best_summary_entry(entries)
            branch_node = tree.add(self._summary_line(branch_label, main_entry))

            for entry in entries:
                if entry is main_entry:
                    continue
                action = str(entry.get('action') or '').lower()
                if action == 'backtrack' or 'backtrack' in action:
                    branch_node.add(self._summary_line('Refinada', entry))

        self.console.print(tree)

    def _configure_console_logging(self) -> None:
        if any(isinstance(handler, RichHandler) for handler in self._logger.handlers):
            return

        handler = RichHandler(console=self.console, rich_tracebacks=True, markup=False)
        handler.setLevel(self._resolve_log_level())
        handler.setFormatter(logging.Formatter('%(message)s'))
        self._logger.setLevel(self._resolve_log_level())
        self._logger.propagate = False
        self._logger.addHandler(handler)

    def _resolve_log_level(self) -> int:
        return getattr(logging, str(self.settings.LOG_LEVEL).upper(), logging.DEBUG)

    @staticmethod
    def _extract_scores(payload: dict[str, Any]) -> dict[str, Any] | None:
        if 'overall_score' in payload:
            return {'overall_score': payload['overall_score']}
        return payload.get('scores')

    @staticmethod
    def _format_branch_label(branch_id: str) -> str:
        mapping = {
            'domain': 'Rama: Dominio',
            'database': 'Rama: Base de Datos',
            'team': 'Rama: Equipo',
        }
        return mapping.get(branch_id, f'Rama: {branch_id}')

    @staticmethod
    def _pick_best_summary_entry(entries: list[dict[str, Any]]) -> dict[str, Any]:
        prioritized = [entry for entry in entries if entry.get('decision') in {'selected', 'discarded', 'kept'}]
        if prioritized:
            return prioritized[-1]
        return entries[-1]

    def _summary_line(self, label: str, entry: dict[str, Any]) -> str:
        score = self._score_from_entry(entry)
        decision = str(entry.get('decision') or '').lower()
        reason = entry.get('decision_reason') or ''

        if decision == 'selected':
            suffix = 'SELECTED'
        elif decision == 'discarded':
            suffix = f'DISCARDED ({reason})' if reason else 'DISCARDED'
        elif decision == 'kept':
            suffix = 'KEPT'
        else:
            suffix = str(entry.get('decision') or entry.get('action') or 'RECORDED').upper()

        score_label = f'Score: {score}' if score is not None else 'Score: N/A'
        return f'[{label}] {score_label} -> {suffix}'

    @staticmethod
    def _score_from_entry(entry: dict[str, Any]) -> Any:
        scores = entry.get('scores')
        if isinstance(scores, dict) and 'overall_score' in scores:
            return scores['overall_score']
        if isinstance(scores, dict):
            numeric_values = [value for value in scores.values() if isinstance(value, (int, float))]
            if numeric_values:
                return round(sum(numeric_values) / len(numeric_values), 2)
        return None
