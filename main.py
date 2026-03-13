from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from agents.diagnostic_agent import DiagnosticAgent
from agents.migration_planner_agent import MigrationPlannerAgent
from config import get_settings
from engine.llm_client import GeminiClient
from engine.tot_search import TreeOfThoughtsSearch
from logging_trace.tracer import Tracer
from models.schemas import MonolithDescription

console = Console()


def _normalize_monolith_payload(payload: dict[str, Any]) -> dict[str, Any]:
    normalized = dict(payload)
    shared_database = normalized.get("shared_database")
    if isinstance(shared_database, str):
        normalized["shared_database"] = bool(shared_database.strip())

    constraints = dict(normalized.get("constraints") or {})
    normalized["constraints"] = {
        "MaxLatencyMs": constraints.get("MaxLatencyMs", constraints.get("max_latency_ms", 500)),
        "ConsistencyRequirement": constraints.get(
            "ConsistencyRequirement",
            constraints.get("consistency_requirement", "eventual"),
        ),
        "TeamSize": constraints.get("TeamSize", constraints.get("team_size", 0)),
        "MaxTeamPerService": constraints.get(
            "MaxTeamPerService",
            constraints.get("max_team_per_service", 0),
        ),
    }
    return normalized


def _load_monolith_description(path: Path) -> MonolithDescription:
    payload = json.loads(path.read_text(encoding="utf-8-sig"))
    return MonolithDescription.model_validate(_normalize_monolith_payload(payload))


def _constraints_dict(monolith: MonolithDescription) -> dict[str, Any]:
    constraints = monolith.constraints
    return {
        "max_latency_ms": constraints.MaxLatencyMs,
        "consistency_requirement": constraints.ConsistencyRequirement,
        "team_size": constraints.TeamSize,
        "max_team_per_service": constraints.MaxTeamPerService,
    }


def _diagnostic_panel_text(report: Any) -> str:
    domain_names = ", ".join(domain.name for domain in report.functional_domains) or "N/A"
    concerns = ", ".join(report.cross_cutting_concerns) or "N/A"
    return (
        f"Dominios funcionales: {domain_names}\n"
        f"Dificultad de descomposicion: {report.decomposition_difficulty}\n"
        f"Riesgos detectados: {len(report.risk_areas)}\n"
        f"Cross-cutting concerns: {concerns}\n"
        f"Motivo: {report.difficulty_reasoning}"
    )


def _migration_summary_table(plan: Any) -> Table:
    table = Table(title="Fase 3: Plan de Migracion", show_lines=True)
    table.add_column("Fase", style="cyan", width=6)
    table.add_column("Nombre", style="magenta")
    table.add_column("Semanas", justify="right", style="green", width=8)
    table.add_column("Servicios")

    for phase in plan.phases:
        table.add_row(
            str(phase.phase_number),
            phase.name,
            str(phase.estimated_weeks),
            ", ".join(phase.services_affected),
        )
    return table


def main() -> int:
    parser = argparse.ArgumentParser(description="MicroServicesAgent CLI")
    parser.add_argument("input_json", help="Ruta al JSON con la descripcion del monolito")
    args = parser.parse_args()

    input_path = Path(args.input_json)
    if not input_path.exists():
        console.print(f"[red]No existe el archivo:[/red] {input_path}")
        return 1

    try:
        settings = get_settings()
        if not settings.GOOGLE_API_KEY or not settings.GOOGLE_API_KEY.get_secret_value():
            console.print("[red]Falta GOOGLE_API_KEY. Define la variable en tu entorno o en .env.[/red]")
            return 1

        tracer = Tracer()
        llm_client = GeminiClient(settings)
        diagnostic_agent = DiagnosticAgent(llm_client, tracer)
        planner_agent = MigrationPlannerAgent(llm_client, tracer)
        tot_search = TreeOfThoughtsSearch(llm_client, settings, tracer)

        monolith = _load_monolith_description(input_path)
        constraints = _constraints_dict(monolith)

        diagnostic_report = diagnostic_agent.analyze(monolith)
        console.print(Panel(_diagnostic_panel_text(diagnostic_report), title="Fase 1: Diagnostico", border_style="blue"))

        winning_architecture, evaluation, history = tot_search.search(diagnostic_report, constraints)
        console.print(
            Panel(
                f"Arquitectura ganadora: {winning_architecture.strategy_used}\n"
                f"Overall score: {evaluation.overall_score}\n"
                f"Recomendacion: {evaluation.recommendation}",
                title="Fase 2: Tree of Thoughts",
                border_style="green",
            )
        )
        tracer.print_tree_summary()

        migration_plan = planner_agent.plan(diagnostic_report, winning_architecture, constraints)
        console.print(_migration_summary_table(migration_plan))

        output_dir = Path("output")
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        result_path = output_dir / f"results_{timestamp}.json"
        result_payload = {
            "monolith_description": monolith.model_dump(by_alias=True),
            "diagnostic_report": diagnostic_report.model_dump(by_alias=True),
            "winning_architecture": winning_architecture.model_dump(by_alias=True),
            "evaluation": evaluation.model_dump(by_alias=True),
            "migration_plan": migration_plan.model_dump(by_alias=True),
            "history": history,
        }
        result_path.write_text(json.dumps(result_payload, ensure_ascii=False, indent=2), encoding="utf-8")

        console.print(f"[bold green]Resultados guardados en:[/bold green] {result_path}")
        console.print(f"[bold cyan]Trace JSONL:[/bold cyan] {tracer.trace_file}")
        return 0
    except ValidationError as exc:
        console.print(Panel(str(exc), title="Error de validacion", border_style="red"))
        return 1
    except ValueError as exc:
        console.print(Panel(str(exc), title="Configuracion invalida", border_style="red"))
        return 1
    except Exception as exc:  # pragma: no cover
        console.print(Panel(str(exc), title="Error inesperado", border_style="red"))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
