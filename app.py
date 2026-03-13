from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import streamlit as st
from pydantic import SecretStr, ValidationError

from agents.diagnostic_agent import DiagnosticAgent
from agents.migration_planner_agent import MigrationPlannerAgent
from config import Settings
from engine.llm_client import GeminiClient
from engine.tot_search import TreeOfThoughtsSearch
from logging_trace.tracer import Tracer
from models.schemas import MonolithDescription

st.set_page_config(page_title="Arquitecto de Microservicios Autonomo", layout="wide")
st.title("️ Arquitecto de Microservicios Autónomo")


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


def _constraints_dict(monolith: MonolithDescription) -> dict[str, Any]:
    constraints = monolith.constraints
    return {
        "max_latency_ms": constraints.MaxLatencyMs,
        "consistency_requirement": constraints.ConsistencyRequirement,
        "team_size": constraints.TeamSize,
        "max_team_per_service": constraints.MaxTeamPerService,
    }


def _load_json_monolith(content: str) -> MonolithDescription:
    return MonolithDescription.model_validate(_normalize_monolith_payload(json.loads(content.lstrip("\ufeff"))))


def _parse_free_text_to_monolith(text: str, llm_client: GeminiClient) -> MonolithDescription:
    system_prompt = (
        "Eres un extractor estructurado. Convierte una descripcion libre de un monolito "
        "en JSON valido que cumpla el schema MonolithDescription. Devuelve solo JSON."
    )
    user_prompt = (
        f"Texto libre del sistema:\n{text}\n\n"
        "Devuelve JSON con esta forma:\n"
        "{\n"
        '  "system_name": "string",\n'
        '  "description": "string",\n'
        '  "modules": [{"name": "string", "description": "string"}],\n'
        '  "shared_database": true,\n'
        '  "known_issues": ["string"],\n'
        '  "constraints": {\n'
        '    "MaxLatencyMs": 500,\n'
        '    "ConsistencyRequirement": "eventual",\n'
        '    "TeamSize": 0,\n'
        '    "MaxTeamPerService": 0\n'
        '  }\n'
        "}"
    )
    response = llm_client.chat(system_prompt, user_prompt)
    return llm_client.parse_json_response(response, MonolithDescription)


def _tree_lines(entries: list[dict[str, Any]]) -> str:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for entry in entries:
        branch_id = entry.get("branch_id")
        if not branch_id:
            continue
        grouped.setdefault(branch_id, []).append(entry)

    lines = ["Tree of Thoughts - Exploracion de Arquitecturas"]
    for branch_id, branch_entries in grouped.items():
        best_score = None
        status = "registrada"
        reason = ""
        for entry in branch_entries:
            scores = entry.get("scores") or {}
            if isinstance(scores, dict) and "overall_score" in scores:
                best_score = scores["overall_score"]
            if entry.get("decision"):
                status = str(entry["decision"])
            if entry.get("decision_reason"):
                reason = str(entry["decision_reason"])
        suffix = f" ({reason})" if reason else ""
        lines.append(f"- {branch_id}: score={best_score} -> {status}{suffix}")
    return "\n".join(lines)


def _phase_timeline(plan: Any) -> None:
    for phase in plan.phases:
        cols = st.columns([1, 3, 1, 3])
        cols[0].metric("Fase", phase.phase_number)
        cols[1].markdown(f"**{phase.name}**\n\n{phase.description}")
        cols[2].metric("Semanas", phase.estimated_weeks)
        cols[3].markdown("**Servicios**\n" + "\n".join(f"- {svc}" for svc in phase.services_affected))
        st.caption(f"Riesgos: {', '.join(phase.risks)}")
        st.caption(f"Rollback: {phase.rollback_strategy}")
        st.divider()


def _build_result_bundle(monolith: MonolithDescription, diagnostic_report: Any, architecture: Any, evaluation: Any, migration_plan: Any, history: list[dict[str, Any]], tracer: Tracer) -> dict[str, Any]:
    return {
        "monolith_description": monolith.model_dump(by_alias=True),
        "diagnostic_report": diagnostic_report.model_dump(by_alias=True),
        "winning_architecture": architecture.model_dump(by_alias=True),
        "evaluation": evaluation.model_dump(by_alias=True),
        "migration_plan": migration_plan.model_dump(by_alias=True),
        "history": history,
        "trace_entries": tracer.get_all_entries(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def _init_state() -> None:
    defaults = {
        "diagnostic_report": None,
        "winning_architecture": None,
        "evaluation": None,
        "history": None,
        "migration_plan": None,
        "result_bundle": None,
        "trace_entries": [],
        "error_message": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


_init_state()

with st.sidebar:
    st.header("Configuracion")
    api_key = st.text_input("GOOGLE_API_KEY", type="password")
    model_name = st.selectbox("Modelo Gemini", ["auto", "gemini-2.0-flash", "gemini-1.5-pro", "gemini-1.5-flash"])

st.subheader("Entrada del sistema")
free_text = st.text_area("Descripcion libre del monolito", height=220, placeholder="Pega aqui una descripcion del sistema...")
uploaded_file = st.file_uploader("O sube un archivo JSON", type=["json"])

if st.button("Analizar Sistema", type="primary"):
    try:
        if not api_key:
            raise ValueError("Ingresa GOOGLE_API_KEY en la barra lateral.")

        settings = Settings(
            GOOGLE_API_KEY=SecretStr(api_key),
            GEMINI_MODEL=model_name,
            TOT_NUM_CANDIDATES=3,
            TOT_MAX_DEPTH=2,
            MAX_LATENCY_MS=500,
            CONSISTENCY_REQUIREMENT="eventual",
            LOG_LEVEL="DEBUG",
        )
        tracer = Tracer()
        llm_client = GeminiClient(settings)
        diagnostic_agent = DiagnosticAgent(llm_client, tracer)
        planner_agent = MigrationPlannerAgent(llm_client, tracer)
        tot_search = TreeOfThoughtsSearch(llm_client, settings, tracer)

        if uploaded_file is not None:
            monolith = _load_json_monolith(uploaded_file.getvalue().decode("utf-8"))
        elif free_text.strip():
            with st.spinner("Interpretando descripcion libre del sistema..."):
                monolith = _parse_free_text_to_monolith(free_text, llm_client)
        else:
            raise ValueError("Proporciona texto libre o sube un JSON.")

        constraints = _constraints_dict(monolith)

        with st.spinner("Analizando sistema monolítico..."):
            diagnostic_report = diagnostic_agent.analyze(monolith)

        with st.spinner("Generando arquitecturas candidatas..."):
            winning_architecture, evaluation, history = tot_search.search(diagnostic_report, constraints)

        with st.spinner("Generando plan de migración..."):
            migration_plan = planner_agent.plan(diagnostic_report, winning_architecture, constraints)

        st.session_state.diagnostic_report = diagnostic_report
        st.session_state.winning_architecture = winning_architecture
        st.session_state.evaluation = evaluation
        st.session_state.history = history
        st.session_state.migration_plan = migration_plan
        st.session_state.trace_entries = tracer.get_all_entries()
        st.session_state.result_bundle = _build_result_bundle(
            monolith,
            diagnostic_report,
            winning_architecture,
            evaluation,
            migration_plan,
            history,
            tracer,
        )
        st.session_state.error_message = None
    except (ValidationError, ValueError, json.JSONDecodeError) as exc:
        st.session_state.error_message = str(exc)
    except Exception as exc:
        st.session_state.error_message = str(exc)

if st.session_state.error_message:
    st.error(st.session_state.error_message)

if st.session_state.diagnostic_report is not None:
    with st.expander("Fase 1: Diagnostico", expanded=True):
        st.json(st.session_state.diagnostic_report.model_dump(by_alias=True))

if st.session_state.history is not None:
    st.subheader("Fase 2: Arquitecturas candidatas")
    branch_map: dict[str, dict[str, Any]] = {}
    for branch in st.session_state.history:
        strategy = branch["strategy"]
        current = branch_map.get(strategy)
        if current is None or branch["status"] == "selected":
            branch_map[strategy] = branch

    tabs = st.tabs(list(branch_map.keys())) if branch_map else []
    for tab, strategy in zip(tabs, branch_map.keys()):
        branch = branch_map[strategy]
        with tab:
            if branch["status"] == "selected":
                st.success("Arquitectura ganadora")
            st.markdown(f"**Estado:** {branch['status']}")
            st.markdown(f"**Razon:** {branch['reason']}")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**Candidato**")
                st.json(branch["candidate"])
            with col2:
                st.markdown("**Evaluacion**")
                st.json(branch["evaluation"])

    st.markdown("**Diagrama del arbol de decisiones**")
    st.code(_tree_lines(st.session_state.trace_entries), language="text")

if st.session_state.migration_plan is not None:
    st.subheader("Fase 3: Plan de migracion")
    _phase_timeline(st.session_state.migration_plan)

if st.session_state.result_bundle is not None:
    payload = json.dumps(st.session_state.result_bundle, ensure_ascii=False, indent=2)
    st.download_button(
        "Descargar reporte completo",
        data=payload,
        file_name=f"microservices_report_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json",
        mime="application/json",
    )

with st.expander("Trazabilidad del Pensamiento"):
    if st.session_state.trace_entries:
        st.dataframe(st.session_state.trace_entries, use_container_width=True)
    else:
        st.info("Todavia no hay trazas registradas.")
