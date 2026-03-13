# MicroServicesAgent

MicroServicesAgent es un arquitecto de software autónomo orientado a descomponer monolitos en microservicios usando Google Gemini. El sistema analiza un monolito, genera varias arquitecturas candidatas, evalúa alternativas con Tree of Thoughts y produce un plan de migración incremental.

## Componentes principales

- `config.py`: carga configuración desde entorno o `.env`
- `models/`: schemas Pydantic del sistema
- `prompts/`: catálogo de prompts Zero-Shot CoT, Few-Shot CoT y ToT
- `agents/`: agentes de diagnóstico, generación, crítica y migración
- `engine/`: cliente Gemini y búsqueda Tree of Thoughts
- `logging_trace/`: trazabilidad de prompts, respuestas y decisiones
- `app.py`: interfaz web con Streamlit
- `main.py`: entrada CLI

## Requisitos

- Python 3.11 o superior
- API key válida de Google Gemini

## Instalación

```bash
python -m venv .venv
```

### Windows PowerShell

```bash
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Linux / macOS

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

## Configuración

Crea un archivo `.env` en la raíz usando `.env.example` como referencia:

```env
GOOGLE_API_KEY=tu-api-key-real
GEMINI_MODEL=gemini-2.0-flash
TOT_NUM_CANDIDATES=3
TOT_MAX_DEPTH=2
MAX_LATENCY_MS=500
CONSISTENCY_REQUIREMENT=eventual
LOG_LEVEL=DEBUG
```

## Ejecución por CLI

El proyecto incluye un ejemplo listo para demo:

[`examples/sample_monolith.json`](D:\Tarea Abel\MicroServicesAgent\examples\sample_monolith.json)

Ejecuta:

```bash
python main.py examples/sample_monolith.json
```

Flujo:

1. Carga configuración y cliente Gemini.
2. Valida el JSON del monolito.
3. Ejecuta diagnóstico.
4. Explora arquitecturas con Tree of Thoughts.
5. Genera el plan de migración.
6. Guarda resultados y trazas en `output/`.

## Ejecución con Streamlit

```bash
streamlit run app.py
```

Luego abre la URL local que indique Streamlit, normalmente:

```text
http://localhost:8501
```

En la interfaz:

1. Ingresa `GOOGLE_API_KEY` en la barra lateral.
2. Selecciona el modelo Gemini.
3. Pega una descripción libre o sube un JSON.
4. Haz clic en `Analizar Sistema`.
5. Revisa diagnóstico, arquitecturas candidatas, plan de migración y trazabilidad.

## Formato de entrada

La entrada estructurada debe seguir el schema `MonolithDescription`. Puedes usar como base:

[`examples/sample_monolith.json`](D:\Tarea Abel\MicroServicesAgent\examples\sample_monolith.json)

También puedes usar texto libre en la app web; el sistema intentará convertirlo primero a una estructura válida.

## Archivos generados

- `output/results_*.json`: reporte consolidado
- `output/trace_*.jsonl`: trazabilidad completa de prompts, respuestas y decisiones

## Documentación adicional

- [`catalog/prompt_engineering_catalog.md`](D:\Tarea Abel\MicroServicesAgent\catalog\prompt_engineering_catalog.md): catálogo completo de ingeniería de prompts
- [`INSTRUCCIONES_EJECUCION.md`](D:\Tarea Abel\MicroServicesAgent\INSTRUCCIONES_EJECUCION.md): versión simple de las instrucciones de ejecución

## Problemas comunes

### Falta `GOOGLE_API_KEY`

Verifica que:

- exista el archivo `.env`, o
- la variable esté definida en tu sesión actual

### Faltan dependencias

Si falla un import como `google.generativeai`, `streamlit` o `rich`:

```bash
pip install -r requirements.txt
```

### Error de validación del input

Si el JSON falla al cargar:

- revisa nombres de campos
- revisa tipos de datos
- compara contra el archivo de ejemplo

## Comandos rápidos

CLI:

```bash
python main.py examples/sample_monolith.json
```

Streamlit:

```bash
streamlit run app.py
```
