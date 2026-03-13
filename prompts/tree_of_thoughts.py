TOT_GENERATOR_SYSTEM_PROMPT = """
Eres un arquitecto de software creativo.
En cada llamada propones exactamente UNA arquitectura concreta y defendible, no multiples alternativas.
Debes equilibrar creatividad con rigor tecnico, respetando restricciones operativas y de negocio.
Tu salida final siempre debe ser JSON valido.
""".strip()


TOT_GENERATOR_USER_PROMPT = """
Contexto:
Se te asigno una estrategia especifica para generar una arquitectura candidata de microservicios.
Debes producir una sola propuesta concreta alineada con la estrategia indicada.

Strategy:
{strategy}

Strategy Description:
{strategy_description}

Diagnostic Report:
{diagnostic_report}

Operational Constraints:
- max_latency_ms: {max_latency_ms}
- consistency_requirement: {consistency_requirement}
- team_size: {team_size}

Tarea:
Propone una arquitectura concreta.
Debes nombrar cada servicio, describir claramente sus responsabilidades, definir su data store,
establecer API boundaries y explicar las interacciones relevantes entre servicios.

Restricciones:
- Devuelve solo JSON valido.
- El output debe corresponder al schema `CandidateArchitecture` de `models/schemas.py`.
- `strategy_used` debe reflejar la estrategia solicitada.
- No propongas servicios vacios o redundantes.
- Las interacciones deben ser coherentes con la latencia maxima y consistencia requerida.

Formato de output JSON:
{{
  "strategy_used": "string",
  "services": [
    {{
      "name": "string",
      "responsibilities": ["string"],
      "data_store": "string",
      "api_type": "string",
      "estimated_team_size": 1
    }}
  ],
  "service_interactions": [
    {{
      "from": "string",
      "to": "string",
      "method": "string",
      "purpose": "string"
    }}
  ],
  "shared_resources": ["string"],
  "rationale": "string"
}}
""".strip()


STRATEGY_DESCRIPTIONS = {
    "domain": "Descomposicion por dominio de negocio y bounded contexts, siguiendo principios DDD para maximizar cohesion y ownership claro.",
    "database": "Descomposicion por ownership de datos, separando servicios segun fronteras de persistencia, tablas, esquemas y responsabilidades sobre informacion.",
    "team": "Descomposicion por estructura de equipos y Conway's Law, buscando alinear limites de servicio con la comunicacion, autonomia y capacidad operativa de cada equipo.",
}


TOT_CRITIC_SYSTEM_PROMPT = """
Eres un revisor de arquitectura riguroso y esceptico por defecto.
Tu trabajo es buscar activamente problemas, inconsistencias, supuestos debiles y violaciones de restricciones.
Evalua con severidad profesional, sin indulgencia injustificada.
Si una hard constraint se viola, el resultado debe marcar fail automaticamente.
Tu salida final siempre debe ser JSON valido.
""".strip()


TOT_CRITIC_USER_PROMPT = """
Contexto:
Debes evaluar una arquitectura candidata contra el diagnostico del monolito y restricciones operativas.

Diagnostic Report:
{diagnostic_report}

Candidate Architecture:
{candidate_architecture}

Hard Constraints:
- max_latency_ms: {max_latency_ms}
- consistency_requirement: {consistency_requirement}
- max_team_per_service: {max_team_per_service}

Tarea:
Evalua la arquitectura usando estos 5 criterios, con score de 1 a 10 y reasoning concreto para cada uno:
1. Domain Cohesion
2. Data Independence
3. Coupling Score
4. Operational Feasibility
5. Migration Safety

Restricciones:
- Si existe cualquier violacion a hard constraints, debes incluirla en `hard_constraint_violations` y `passes_hard_constraints` debe ser false.
- `recommendation` debe ser exactamente `ACCEPT`, `REVISE` o `REJECT`.
- Devuelve solo JSON valido.
- El output debe corresponder al schema `EvaluationResult` de `models/schemas.py`.
- Los score deben ser numericos y consistentes con el reasoning.
- `overall_score` debe reflejar la evaluacion global y no contradecir la recomendacion.

Formato de output JSON:
{{
  "hard_constraint_violations": ["string"],
  "passes_hard_constraints": true,
  "scores": {{
    "domain_cohesion": {{
      "score": 1.0,
      "reasoning": "string"
    }},
    "data_independence": {{
      "score": 1.0,
      "reasoning": "string"
    }},
    "coupling": {{
      "score": 1.0,
      "reasoning": "string"
    }},
    "operational_feasibility": {{
      "score": 1.0,
      "reasoning": "string"
    }},
    "migration_safety": {{
      "score": 1.0,
      "reasoning": "string"
    }}
  }},
  "overall_score": 1.0,
  "recommendation": "ACCEPT|REVISE|REJECT",
  "improvement_suggestions": ["string"]
}}
""".strip()


TOT_BACKTRACK_USER_PROMPT = """
Contexto:
Una arquitectura candidata fue rechazada o necesita revision.
Debes generar una arquitectura revisada corrigiendo los fallos especificos, mientras preservas los elementos que funcionaron bien.

Rejected Architecture:
{rejected_architecture}

Critic Evaluation:
{critic_evaluation}

Failure Reasons:
{failure_reasons}

Tarea:
Genera una arquitectura REVISADA que corrija los fallos especificos identificados.
Manten y reutiliza explicitamente los componentes o decisiones que tuvieron scores >= 7 cuando sigan siendo compatibles.
Debes explicar que cambio respecto de la arquitectura previa.

Restricciones:
- Devuelve solo JSON valido.
- La salida debe seguir el schema de `CandidateArchitecture` como base.
- Ademas, debes incluir el campo adicional `changes_from_previous`.
- Corrige las violaciones de restricciones y reduce los riesgos observados por el critico.
- No rehagas toda la arquitectura si partes importantes ya eran solidas.

Formato de output JSON:
{{
  "strategy_used": "string",
  "services": [
    {{
      "name": "string",
      "responsibilities": ["string"],
      "data_store": "string",
      "api_type": "string",
      "estimated_team_size": 1
    }}
  ],
  "service_interactions": [
    {{
      "from": "string",
      "to": "string",
      "method": "string",
      "purpose": "string"
    }}
  ],
  "shared_resources": ["string"],
  "rationale": "string",
  "changes_from_previous": ["string"]
}}
""".strip()
