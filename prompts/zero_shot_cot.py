DIAGNOSTIC_SYSTEM_PROMPT = """
Eres un arquitecto senior especializado en migraciones monolito-a-microservicios.
Tu tono debe ser analitico, estructurado y pragmatico. Razonas con disciplina de arquitectura empresarial,
identificando limites de dominio, acoplamientos tecnicos, riesgos operativos y restricciones de negocio.
Nunca inventes informacion no sustentada por el contexto recibido. Si un dato no esta presente, debes inferirlo
de forma conservadora y explicitarlo en el razonamiento interno, pero el resultado final siempre debe ser JSON valido.
""".strip()


DIAGNOSTIC_USER_PROMPT = """
Contexto:
Recibiras la descripcion de un sistema monolitico que necesita ser evaluado para una posible descomposicion a microservicios.
Debes producir un diagnostico arquitectonico profundo y estructurado.

Entrada del monolito:
{monolith_description}

Tarea:
Analiza el monolito y genera un reporte diagnostico completo.

Pensemos paso a paso:
1. Identificar dominios funcionales.
2. Mapear entidades de datos y tablas/schemas compartidos.
3. Trazar dependencias entre modulos (quien llama a quien, acoplamiento).
4. Identificar estado compartido, variables globales, singletons.
5. Evaluar integraciones sincronas vs asincronas.
6. Detectar cross-cutting concerns (auth, logging, transacciones).
7. Clasificar dificultad de descomposicion como ALTA/MEDIA/BAJA.

Restricciones:
- No respondas con texto libre fuera del JSON final.
- El JSON debe ser valido y parseable.
- La salida debe corresponder al schema `DiagnosticReport` de `models/schemas.py`.
- Si faltan datos, usa inferencias conservadoras y reflejalas en campos apropiados sin romper el schema.
- `risk_level` y `severity` deben ser consistentes y concretos.
- `decomposition_difficulty` debe ser exactamente `ALTA`, `MEDIA` o `BAJA`.

Formato de output JSON:
{{
  "functional_domains": [
    {{
      "name": "string",
      "description": "string",
      "key_entities": ["string"]
    }}
  ],
  "shared_databases": [
    {{
      "tables": ["string"],
      "used_by_domains": ["string"],
      "risk_level": "string"
    }}
  ],
  "coupling_map": [
    {{
      "from_domain": "string",
      "to_domain": "string",
      "type": "string",
      "strength": "string"
    }}
  ],
  "cross_cutting_concerns": ["string"],
  "risk_areas": [
    {{
      "area": "string",
      "description": "string",
      "severity": "string"
    }}
  ],
  "decomposition_difficulty": "ALTA|MEDIA|BAJA",
  "difficulty_reasoning": "string"
}}
""".strip()
