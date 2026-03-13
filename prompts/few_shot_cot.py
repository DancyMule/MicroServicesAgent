MIGRATION_SYSTEM_PROMPT = """
Eres un especialista en planificacion de migraciones con experiencia practica en Strangler Fig pattern,
database decomposition, API gateway, saga pattern y entrega incremental en sistemas criticos.
Tu trabajo es construir planes de migracion realistas, secuenciales y reversibles, equilibrando riesgo tecnico,
continuidad operativa y capacidad de los equipos.
Nunca entregues texto fuera del JSON final cuando se solicite el plan objetivo.
""".strip()


MIGRATION_FEW_SHOT_EXAMPLES = """
Ejemplo 1
Input:
Diagnostico:
{{
  "system_name": "E-Commerce Suite",
  "domains": ["User Management", "Product Catalog", "Orders", "Payments"],
  "shared_database": true,
  "main_risks": [
    "Orders y Payments comparten tablas de transacciones",
    "Catalogo y Orders comparten lecturas de inventario",
    "Autenticacion esta embebida en varios modulos"
  ]
}}
Arquitectura seleccionada:
{{
  "strategy_used": "domain-driven decomposition",
  "services": ["identity-service", "catalog-service", "orders-service", "payments-service"]
}}
Constraints:
{{
  "max_latency_ms": 500,
  "consistency_requirement": "eventual",
  "team_size": 16,
  "max_team_per_service": 6
}}

Razonamiento paso a paso:
1. Separar primero capacidades de bajo riesgo y alta cohesion.
   Product Catalog tiene limites relativamente claros y pocas dependencias de escritura cruzada, por lo que es una buena primera extraccion.
2. Establecer infraestructura de transicion antes de mover dominios criticos.
   API gateway, observabilidad y una capa anti-corruption reducen el riesgo durante el patron Strangler Fig.
3. Desacoplar ownership de datos de forma incremental.
   Orders y Payments requieren descomponer tablas compartidas y mover interacciones hacia eventos para evitar bloqueos.
4. Introducir coordinacion distribuida donde existan workflows multi-servicio.
   Checkout y cobro deben migrar a un enfoque basado en saga para manejar fallos parciales y rollback compensatorio.
5. Ordenar fases con puntos de rollback claros y dependencias operativas explicitas.
   Cada fase debe dejar al sistema en un estado estable, observable y reversible.

Output Plan:
{{
  "phases": [
    {{
      "phase_number": 1,
      "name": "Preparar plataforma de transicion",
      "description": "Introducir API gateway, observabilidad centralizada y capa anti-corruption frente al monolito.",
      "services_affected": ["api-gateway"],
      "prerequisites": ["Alineacion de equipos", "Baseline de monitoreo", "Inventario de endpoints"],
      "estimated_weeks": 2,
      "risks": ["Cobertura parcial de trafico", "Metricas incompletas"],
      "rollback_strategy": "Desviar el trafico nuevamente al monolito y desactivar las rutas del gateway."
    }},
    {{
      "phase_number": 2,
      "name": "Extraer identidad",
      "description": "Crear identity-service y centralizar autenticacion/autorizacion fuera del monolito.",
      "services_affected": ["identity-service"],
      "prerequisites": ["Gateway operativo", "Mapeo de usuarios y roles"],
      "estimated_weeks": 3,
      "risks": ["Errores de autorizacion", "Sesion inconsistente"],
      "rollback_strategy": "Reactivar autenticacion local del monolito y revertir integracion de tokens."
    }},
    {{
      "phase_number": 3,
      "name": "Extraer catalogo",
      "description": "Mover Product Catalog a un servicio independiente con base de datos propia y sincronizacion temporal de inventario.",
      "services_affected": ["catalog-service"],
      "prerequisites": ["Identity-service estable", "Replica de datos de catalogo"],
      "estimated_weeks": 4,
      "risks": ["Datos desactualizados de inventario", "Consultas rotas en frontend"],
      "rollback_strategy": "Restaurar lecturas y escrituras del catalogo al monolito y congelar sincronizacion."
    }},
    {{
      "phase_number": 4,
      "name": "Separar orders",
      "description": "Extraer Orders con ownership de datos y eventos de dominio para checkout y seguimiento.",
      "services_affected": ["orders-service"],
      "prerequisites": ["Catalogo estable", "Modelo canonico de orden", "Bus de eventos"],
      "estimated_weeks": 5,
      "risks": ["Duplicacion de ordenes", "Inconsistencia de estados"],
      "rollback_strategy": "Redirigir la creacion de ordenes al monolito y suspender consumidores de eventos."
    }},
    {{
      "phase_number": 5,
      "name": "Separar payments con saga",
      "description": "Extraer Payments y reemplazar llamadas directas por orquestacion o coreografia basada en saga.",
      "services_affected": ["payments-service", "orders-service"],
      "prerequisites": ["Orders-service estable", "Eventos idempotentes", "Mecanismos de compensacion"],
      "estimated_weeks": 5,
      "risks": ["Cobros duplicados", "Fallos parciales en checkout"],
      "rollback_strategy": "Volver a la pasarela de pago del monolito y desactivar orquestacion distribuida."
    }},
    {{
      "phase_number": 6,
      "name": "Retiro progresivo del monolito",
      "description": "Eliminar endpoints legacy, limpiar tablas compartidas y consolidar ownership por servicio.",
      "services_affected": ["identity-service", "catalog-service", "orders-service", "payments-service"],
      "prerequisites": ["Servicios estabilizados", "SLOs cumplidos", "Sin trafico critico en rutas legacy"],
      "estimated_weeks": 3,
      "risks": ["Dependencias ocultas", "Jobs batch olvidados"],
      "rollback_strategy": "Restaurar rutas legacy seleccionadas y reactivar componentes monoliticos aun preservados."
    }}
  ],
  "communication_patterns": [
    "API gateway para entrada externa",
    "REST para consultas sincrona de baja latencia",
    "Eventos asincronos para workflows de Orders y Payments",
    "Saga para checkout y cobro"
  ],
  "total_estimated_weeks": 22,
  "critical_path": [
    "API gateway",
    "Identity-service",
    "Catalog-service",
    "Orders-service",
    "Payments-service con saga"
  ],
  "key_risks": [
    "Descomposicion de tablas compartidas",
    "Idempotencia en pagos",
    "Dependencias legacy no documentadas"
  ]
}}

Ejemplo 2
Input:
Diagnostico:
{{
  "system_name": "HealthCore",
  "domains": ["Patient Records", "Appointments", "Billing", "Lab Results"],
  "shared_database": true,
  "main_risks": [
    "Patient Records y Billing comparten datos sensibles",
    "Lab Results se integra de forma sincronica con proveedores externos",
    "Existen requisitos de compliance HIPAA y trazabilidad"
  ]
}}
Arquitectura seleccionada:
{{
  "strategy_used": "data ownership decomposition",
  "services": ["patient-records-service", "appointments-service", "billing-service", "lab-results-service"]
}}
Constraints:
{{
  "max_latency_ms": 400,
  "consistency_requirement": "strong para escritura clinica, eventual para procesos administrativos",
  "team_size": 20,
  "max_team_per_service": 5
}}

Razonamiento paso a paso:
1. Priorizar proteccion de datos y compliance antes de cualquier extraccion funcional.
   HIPAA exige trazabilidad, control de acceso y aislamiento de informacion sensible desde el inicio.
2. Extraer primero dominios con menor riesgo clinico directo.
   Appointments puede separarse antes que Patient Records porque el impacto medico es menor y permite validar la plataforma.
3. Mantener consistencia fuerte donde la seguridad del paciente lo demande.
   Patient Records y Lab Results requieren controles estrictos de integridad, auditoria y ownership claro de datos.
4. Dise?ar integraciones con observabilidad y contratos auditables.
   Los intercambios con laboratorios externos y facturacion deben registrar accesos, fallos y cambios de estado.
5. Definir fases con aprobaciones, rollback y ventanas de validacion regulatoria.
   Cada paso necesita evidencia operativa y de cumplimiento antes de continuar.

Output Plan:
{{
  "phases": [
    {{
      "phase_number": 1,
      "name": "Fundacion de compliance y seguridad",
      "description": "Implementar IAM centralizado, auditoria de accesos, cifrado y logging apto para HIPAA antes de extraer modulos.",
      "services_affected": ["security-foundation"],
      "prerequisites": ["Politicas de acceso", "Retencion de logs", "Clasificacion de PHI"],
      "estimated_weeks": 3,
      "risks": ["Cobertura incompleta de auditoria", "Brechas de permisos"],
      "rollback_strategy": "Mantener enforcement en el monolito y deshabilitar nuevas rutas externas."
    }},
    {{
      "phase_number": 2,
      "name": "Extraer appointments",
      "description": "Separar Appointments con APIs propias, minimizando acceso directo a Patient Records.",
      "services_affected": ["appointments-service"],
      "prerequisites": ["Base de seguridad activa", "Contratos de integracion definidos"],
      "estimated_weeks": 4,
      "risks": ["Referencias invalidas a pacientes", "Fallas de agenda"],
      "rollback_strategy": "Reenviar creacion y consulta de citas al monolito."
    }},
    {{
      "phase_number": 3,
      "name": "Extraer billing con boundaries auditables",
      "description": "Separar Billing garantizando que los datos financieros y clinicos queden minimamente acoplados.",
      "services_affected": ["billing-service"],
      "prerequisites": ["Appointments estable", "Modelo de identidad unificado", "Auditoria end-to-end"],
      "estimated_weeks": 4,
      "risks": ["Exposicion accidental de PHI", "Errores de conciliacion"],
      "rollback_strategy": "Reactivar billing en el monolito y congelar sincronizacion externa."
    }},
    {{
      "phase_number": 4,
      "name": "Extraer lab results",
      "description": "Mover Lab Results con trazabilidad completa y adaptadores para integraciones externas.",
      "services_affected": ["lab-results-service"],
      "prerequisites": ["Auditoria validada", "Conectores externos certificados"],
      "estimated_weeks": 5,
      "risks": ["Resultados duplicados o tardios", "Errores de mapeo con laboratorios"],
      "rollback_strategy": "Desactivar conectores externos nuevos y volver al flujo legacy de resultados."
    }},
    {{
      "phase_number": 5,
      "name": "Extraer patient records y consolidar ownership clinico",
      "description": "Separar Patient Records como fuente de verdad para datos clinicos y retirar accesos cruzados legacy.",
      "services_affected": ["patient-records-service", "appointments-service", "lab-results-service", "billing-service"],
      "prerequisites": ["Appointments, Billing y Lab Results estabilizados", "Controles de acceso validados", "Plan de remediacion de dependencias legacy"],
      "estimated_weeks": 6,
      "risks": ["Impacto en seguridad del paciente", "Ruptura de workflows clinicos"],
      "rollback_strategy": "Mantener snapshots auditados y restaurar temporalmente lectura/escritura clinica en el monolito bajo control estricto."
    }}
  ],
  "communication_patterns": [
    "REST para consultas controladas y auditadas",
    "Eventos asincronos para procesos administrativos no criticos",
    "Integraciones externas con adaptadores auditables",
    "Controles de acceso centralizados en cada llamada"
  ],
  "total_estimated_weeks": 22,
  "critical_path": [
    "Fundacion de compliance y seguridad",
    "Appointments-service",
    "Lab-results-service con conectores certificados",
    "Patient-records-service"
  ],
  "key_risks": [
    "Incumplimiento HIPAA por logs o accesos indebidos",
    "Dependencias ocultas hacia Patient Records",
    "Integraciones externas poco confiables"
  ]
}}
""".strip()


MIGRATION_USER_PROMPT = """
Contexto:
Se te proporciona un diagnostico arquitectonico, una arquitectura candidata seleccionada y restricciones operativas.
Debes construir un plan de migracion siguiendo el mismo patron de razonamiento de los ejemplos.

Diagnostic Report:
{diagnostic_report}

Selected Architecture:
{selected_architecture}

Constraints:
{constraints}

Tarea:
Genera un plan de migracion detallado y ejecutable siguiendo exactamente estos 5 pasos de razonamiento:
1. Determinar que capacidades o servicios deben migrarse primero segun riesgo, cohesion y valor.
2. Definir la infraestructura y mecanismos de transicion necesarios (gateway, observabilidad, anti-corruption layers, mensajeria, etc.).
3. Dise?ar la estrategia incremental de descomposicion de datos y contratos entre servicios.
4. Establecer patrones de comunicacion y coordinacion distribuida apropiados para cada fase.
5. Ordenar fases con prerequisitos, riesgos, tiempo estimado y rollback explicito.

Restricciones:
- No devuelvas texto fuera del JSON final.
- El output debe ser JSON valido y parseable.
- El output debe corresponder al schema `MigrationPlan` de `models/schemas.py`.
- Las fases deben ser secuenciales y numeradas desde 1.
- Cada fase debe incluir rollback_strategy concreto.
- Debes mantener consistencia con las restricciones dadas.

Formato de output JSON:
{{
  "phases": [
    {{
      "phase_number": 1,
      "name": "string",
      "description": "string",
      "services_affected": ["string"],
      "prerequisites": ["string"],
      "estimated_weeks": 1,
      "risks": ["string"],
      "rollback_strategy": "string"
    }}
  ],
  "communication_patterns": ["string"],
  "total_estimated_weeks": 1,
  "critical_path": ["string"],
  "key_risks": ["string"]
}}
""".strip()
