# Catálogo de Ingeniería de Prompts

## 1. Introducción

MicroServicesAgent es un arquitecto de software autónomo orientado a analizar un monolito, proponer arquitecturas candidatas de microservicios y construir un plan de migración incremental. El sistema usa Google Gemini como motor LLM, pero no delega toda la decisión a un único prompt monolítico. En cambio, separa el problema en fases cognitivas distintas: diagnóstico, exploración arquitectónica y planificación de migración. Esta separación reduce ambigüedad, permite trazabilidad y hace más fácil controlar la calidad del razonamiento.

El propósito del sistema es convertir descripciones de monolitos, ya sea estructuradas o semi-estructuradas, en artefactos arquitectónicos accionables. Los artefactos principales son tres: `DiagnosticReport`, `CandidateArchitecture` y `MigrationPlan`. Cada uno responde a una necesidad distinta. El diagnóstico identifica dominios, dependencias y riesgos; la fase Tree of Thoughts explora varias arquitecturas y las somete a crítica; la fase final traduce la arquitectura ganadora a una secuencia de migración realista, con prerequisitos, riesgos y rollback.

El sistema utiliza tres técnicas de prompting principales:

1. `Zero-Shot Chain-of-Thought` para diagnóstico.
   Se eligió porque cada monolito presenta una topología distinta de dominios, acoplamientos y deuda técnica. En esta etapa no conviene anclar demasiado al modelo con ejemplos previos, ya que eso puede inducir sesgo por similitud superficial. Se necesita que el modelo razone desde primeros principios sobre la entrada específica.

2. `Few-Shot Chain-of-Thought` para planificación de migración.
   Se eligió porque la planeación incremental sí se beneficia de patrones previos. Los ejemplos ofrecen una estructura de razonamiento reusable: ordenar fases, preparar la plataforma de transición, separar ownership de datos, introducir observabilidad y definir rollback. Esto reduce alucinaciones y aumenta consistencia.

3. `Tree of Thoughts` para exploración de arquitectura.
   Se eligió porque la descomposición arquitectónica es un espacio de decisión multidimensional. No hay una única respuesta obvia y los trade-offs entre cohesión, independencia de datos, latencia, consistencia y estructura de equipos obligan a explorar varias rutas. El patrón generador-crítico-backtracking ayuda a evitar sesgo de confirmación.

## 2. Catálogo de Prompts

### P-001

| Campo | Valor |
|-------|-------|
| ID | P-001 |
| Nombre | Diagnóstico del Monolito - System Prompt |
| Archivo | `prompts/zero_shot_cot.py` |
| Técnica | Zero-Shot CoT |
| Rol del Sistema | `Eres un arquitecto senior especializado en migraciones monolito-a-microservicios. Tu tono debe ser analitico, estructurado y pragmatico... el resultado final siempre debe ser JSON valido.` |
| Contexto | No recibe datos de negocio directamente; define la identidad del agente que analizará la descripción del monolito. |
| Tarea | Establecer una postura experta de arquitectura empresarial, énfasis en acoplamiento, riesgos, límites de dominio y rigor estructural. |
| Restricciones | No inventar información, inferir conservadoramente y producir un resultado final en JSON válido. |
| Disparador CoT | No tiene disparador explícito; prepara el marco cognitivo del razonamiento. |

### P-002

| Campo | Valor |
|-------|-------|
| ID | P-002 |
| Nombre | Diagnóstico del Monolito - User Prompt |
| Archivo | `prompts/zero_shot_cot.py` |
| Técnica | Zero-Shot CoT |
| Rol del Sistema | Hereda el rol del arquitecto senior definido en `DIAGNOSTIC_SYSTEM_PROMPT`. |
| Contexto | Recibe `{monolith_description}` serializado desde `MonolithDescription`. |
| Tarea | Generar un `DiagnosticReport` con dominios funcionales, riesgos de base compartida, mapa de acoplamiento, cross-cutting concerns y dificultad de descomposición. |
| Restricciones | Solo JSON válido, compatible con `DiagnosticReport`, sin texto libre fuera del JSON, con `decomposition_difficulty` en `ALTA`, `MEDIA` o `BAJA`. |
| Disparador CoT | `Pensemos paso a paso:` seguido de 7 pasos numerados explícitos. |

### P-003

| Campo | Valor |
|-------|-------|
| ID | P-003 |
| Nombre | Plan de Migración - System Prompt |
| Archivo | `prompts/few_shot_cot.py` |
| Técnica | Few-Shot CoT |
| Rol del Sistema | `Eres un especialista en planificacion de migraciones con experiencia practica en Strangler Fig pattern, database decomposition, API gateway, saga pattern...` |
| Contexto | Define el marco experto para interpretar diagnósticos y arquitecturas candidatas como planes de transición ejecutables. |
| Tarea | Forzar al modelo a priorizar secuenciación, reversibilidad, continuidad operativa y realismo de implementación. |
| Restricciones | No entregar texto fuera del JSON final cuando se solicite el plan objetivo. |
| Disparador CoT | Implícito; se apoya en los ejemplos few-shot y en la secuencia de 5 pasos. |

### P-004

| Campo | Valor |
|-------|-------|
| ID | P-004 |
| Nombre | Plan de Migración - Ejemplos Few-Shot |
| Archivo | `prompts/few_shot_cot.py` |
| Técnica | Few-Shot CoT |
| Rol del Sistema | Funciona como memoria demostrativa del patrón de resolución esperado. |
| Contexto | Incluye 2 ejemplares completos: un e-commerce con 6 fases y un sistema healthcare con 5 fases y foco en HIPAA. |
| Tarea | Anclar el razonamiento del modelo mostrando Input -> Razonamiento paso a paso -> Output Plan. |
| Restricciones | Mantener la estructura de razonamiento, separar claramente fases, prerequisitos, riesgos y rollback. |
| Disparador CoT | `Razonamiento paso a paso:` con 5 pasos en cada ejemplo. |

### P-005

| Campo | Valor |
|-------|-------|
| ID | P-005 |
| Nombre | Plan de Migración - User Prompt |
| Archivo | `prompts/few_shot_cot.py` |
| Técnica | Few-Shot CoT |
| Rol del Sistema | Hereda el rol del especialista en migraciones. |
| Contexto | Recibe `{diagnostic_report}`, `{selected_architecture}` y `{constraints}`. |
| Tarea | Producir un `MigrationPlan` detallado siguiendo los mismos 5 pasos de razonamiento de los ejemplos. |
| Restricciones | Solo JSON válido, compatible con `MigrationPlan`, fases secuenciales numeradas desde 1 y rollback explícito en cada fase. |
| Disparador CoT | `Genera un plan de migracion... siguiendo exactamente estos 5 pasos de razonamiento:` |

### P-006

| Campo | Valor |
|-------|-------|
| ID | P-006 |
| Nombre | Generador de Arquitectura ToT |
| Archivo | `prompts/tree_of_thoughts.py` |
| Técnica | Tree of Thoughts |
| Rol del Sistema | `Eres un arquitecto de software creativo... propones exactamente UNA arquitectura concreta y defendible...` |
| Contexto | Recibe `{strategy}`, `{strategy_description}`, `{diagnostic_report}`, `{max_latency_ms}`, `{consistency_requirement}` y `{team_size}`. |
| Tarea | Proponer una `CandidateArchitecture` concreta alineada con una estrategia específica: dominio, datos o equipos. |
| Restricciones | Solo JSON válido, compatible con `CandidateArchitecture`, sin servicios redundantes y con interacciones coherentes con latencia y consistencia. |
| Disparador CoT | No usa frase CoT explícita; el árbol emerge al ejecutar el prompt varias veces con estrategias distintas. |

### P-007

| Campo | Valor |
|-------|-------|
| ID | P-007 |
| Nombre | Crítico de Arquitectura ToT |
| Archivo | `prompts/tree_of_thoughts.py` |
| Técnica | Tree of Thoughts |
| Rol del Sistema | `Eres un revisor de arquitectura riguroso y esceptico por defecto... busca activamente problemas...` |
| Contexto | Recibe `{diagnostic_report}`, `{candidate_architecture}`, `{max_latency_ms}`, `{consistency_requirement}` y `{max_team_per_service}`. |
| Tarea | Evaluar el candidato en 5 criterios cuantificados y decidir `ACCEPT`, `REVISE` o `REJECT`. |
| Restricciones | Hard constraints explícitas, `passes_hard_constraints` obligatorio, scores numéricos 1-10, JSON válido compatible con `EvaluationResult`. |
| Disparador CoT | `Evalua la arquitectura usando estos 5 criterios...` con evaluación estructurada en cinco dimensiones. |

### P-008

| Campo | Valor |
|-------|-------|
| ID | P-008 |
| Nombre | Backtracking ToT |
| Archivo | `prompts/tree_of_thoughts.py` |
| Técnica | Tree of Thoughts |
| Rol del Sistema | Reutiliza el marco del generador, pero condicionado por una evaluación crítica previa. |
| Contexto | Recibe `{rejected_architecture}`, `{critic_evaluation}` y `{failure_reasons}`. |
| Tarea | Generar una arquitectura revisada corrigiendo fallos específicos y preservando elementos con scores mayores o iguales a 7. |
| Restricciones | Solo JSON válido, base `CandidateArchitecture` más `changes_from_previous`, sin rehacer toda la solución si había partes sólidas. |
| Disparador CoT | `Genera una arquitectura REVISADA que corrija los fallos especificos identificados.` |

## 3. Justificación de Diseño

La elección de `Zero-Shot CoT` para la fase de diagnóstico responde a una propiedad central del problema: cada monolito es un artefacto histórico irrepetible. Dos sistemas del mismo dominio pueden tener acoplamientos completamente distintos, ya sea por decisiones de equipo, deuda técnica, integraciones heredadas o una base de datos compartida usada de forma no uniforme. Si se introdujeran ejemplos previos demasiado concretos, el modelo correría el riesgo de “encajar” el caso actual dentro de un patrón conocido, omitiendo señales específicas de la entrada real. Por eso el prompt de diagnóstico obliga a razonar paso a paso, pero no condiciona con casos previos. La estructura numerada de siete pasos aporta control sin imponer analogías artificiales.

La elección de `Few-Shot CoT` para la migración es distinta porque el espacio del problema cambia. Una vez que ya existe un diagnóstico y una arquitectura seleccionada, la tarea no es descubrir la estructura oculta del sistema, sino construir un camino de transición realista. En este tipo de tarea sí conviene anclar con ejemplos, porque los patrones de migración incremental tienden a repetirse: gateway, observabilidad, anti-corruption layer, extracción de dominios de menor riesgo, separación de ownership de datos, mensajería, saga y desmantelamiento del legado. Los dos ejemplos del catálogo no buscan copiar dominio, sino transmitir forma de razonamiento. Eso reduce alucinaciones y ayuda a que el modelo produzca fases con prerequisitos y rollback en lugar de una lista superficial de deseos arquitectónicos.

La elección de `Tree of Thoughts` para la arquitectura responde a la naturaleza combinatoria de la descomposición a microservicios. No basta con una sola respuesta generada “de corrido”, porque la calidad de una arquitectura depende del ángulo desde el cual se la observe. Una partición por bounded contexts puede maximizar cohesión, pero generar latencia o desalineación con la estructura real del equipo. Una partición por ownership de datos puede mejorar independencia de persistencia, pero crear servicios con semántica de negocio débil. Una partición por Conway’s Law puede ser operacionalmente viable, pero comprometer pureza de dominio. La técnica ToT permite explorar ramas distintas y compararlas explícitamente.

Separar los roles de generador y crítico dentro de ToT fue una decisión deliberada para combatir sesgo de confirmación. Si el mismo prompt genera y evalúa, existe una tendencia estadística a racionalizar la propia propuesta. Al introducir un crítico “escéptico por defecto” con hard constraints explícitas, el sistema fuerza un desacople cognitivo: primero se produce una hipótesis arquitectónica; luego se la intenta romper. Este patrón se aproxima más al proceso real de revisión arquitectónica entre pares. Además, habilita backtracking: en vez de descartar toda la solución, el sistema puede refinarla preservando lo que ya funcionaba bien.

## 4. Control de Versiones de Prompts

### Evolución del prompt de Diagnóstico

| Versión | Prompt | Cambio Realizado | Falla Detectada | Resultado |
|---------|--------|-----------------|-----------------|-----------|
| v1.0 | Diagnóstico | Prompt inicial tipo “analiza este monolito” | El modelo listaba módulos pero no identificaba acoplamiento ni datos compartidos | Incompleto |
| v1.1 | Diagnóstico | Se añadió salida JSON esperada | Mejoró estructura, pero seguía omitiendo estado compartido y concerns transversales | Parcial |
| v1.2 | Diagnóstico | Se añadió “Pensemos paso a paso” sin numeración fija | El modelo razonaba, pero con orden variable y cobertura inconsistente | Mejor pero inestable |
| v2.0 | Diagnóstico | Se definieron 7 pasos numerados explícitos y clasificación ALTA/MEDIA/BAJA | Se resolvió la falta de cobertura sistemática | Excelente |

### Evolución del prompt Crítico ToT

| Versión | Prompt | Cambio Realizado | Falla Detectada | Resultado |
|---------|--------|-----------------|-----------------|-----------|
| v1.0 | Crítico ToT | Prompt genérico “evalúa esta arquitectura” | El modelo tendía a aprobar casi cualquier propuesta | Poco útil |
| v1.1 | Crítico ToT | Se añadió rol “escéptico por defecto” | Detectaba más problemas, pero seguía sin penalizar lo suficiente | Mejorado |
| v1.2 | Crítico ToT | Se incorporaron 5 criterios con score de 1 a 10 y reasoning | La crítica se volvió más granular, pero aún ignoraba restricciones duras | Parcial |
| v2.0 | Crítico ToT | Se añadieron hard constraints explícitas, `passes_hard_constraints` y recomendaciones `ACCEPT/REVISE/REJECT` | La evaluación pasó a ser rigurosa y utilizable para poda automática | Excelente |

## 5. Diagrama de Flujo

```text
+---------------------------+
| Input del Monolito        |
| JSON o texto libre        |
+-------------+-------------+
              |
              v
+---------------------------+
| FASE 1: Diagnóstico       |
| DiagnosticAgent           |
| Zero-Shot CoT             |
+-------------+-------------+
              |
              v
+---------------------------+
| DiagnosticReport          |
+-------------+-------------+
              |
              v
+---------------------------+
| FASE 2: Tree of Thoughts  |
| ArchitectAgent            |
|  - Rama dominio           |
|  - Rama datos             |
|  - Rama equipo            |
+-------------+-------------+
              |
              v
+---------------------------+
| CriticAgent evalúa        |
| 5 scores + hard constraints|
+-------------+-------------+
              |
      +-------+--------+
      |                |
      v                v
+-----------+    +----------------+
| Poda      |    | Backtracking   |
| descarta  |    | refina rama    |
+-----+-----+    +--------+-------+
      |                   |
      +---------+---------+
                |
                v
+---------------------------+
| Arquitectura Ganadora     |
| CandidateArchitecture     |
+-------------+-------------+
              |
              v
+---------------------------+
| FASE 3: Migración         |
| MigrationPlannerAgent     |
| Few-Shot CoT              |
+-------------+-------------+
              |
              v
+---------------------------+
| MigrationPlan             |
+-------------+-------------+
              |
              v
+---------------------------+
| Output final + trace JSONL|
+---------------------------+
```

Este catálogo muestra que la ingeniería de prompts en MicroServicesAgent no consiste en redactar instrucciones aisladas, sino en diseñar un sistema cognitivo compuesto. Cada prompt tiene un rol delimitado, un tipo de entrada, una responsabilidad de salida y un mecanismo de control. La calidad del entregable final depende de que el diagnóstico sea profundo, de que la arquitectura sea explorada desde varias ramas y de que el plan de migración use ejemplos como anclas operativas. La combinación de Zero-Shot CoT, Few-Shot CoT y Tree of Thoughts ofrece un balance entre flexibilidad, estructura y capacidad crítica, que es precisamente lo que exige un problema de descomposición de monolitos a microservicios.
