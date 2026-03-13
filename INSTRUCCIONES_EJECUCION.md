# Instrucciones de Ejecucion

## 1. Requisitos previos

- Python 3.11 o superior
- Una API key valida de Google Gemini
- Estar ubicado en la raiz del proyecto `MicroServicesAgent`

## 2. Instalar dependencias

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

## 3. Configurar variables de entorno

Crear un archivo `.env` en la raiz del proyecto usando `.env.example` como base.

Ejemplo:

```env
GOOGLE_API_KEY=tu-api-key-real
GEMINI_MODEL=gemini-2.0-flash
TOT_NUM_CANDIDATES=3
TOT_MAX_DEPTH=2
MAX_LATENCY_MS=500
CONSISTENCY_REQUIREMENT=eventual
LOG_LEVEL=DEBUG
```

## 4. Ejecutar la version CLI

El sistema incluye un ejemplo en:

`examples/sample_monolith.json`

Ejecutar:

```bash
python main.py examples/sample_monolith.json
```

Flujo esperado:

1. Carga configuracion y API key.
2. Valida el JSON del monolito.
3. Ejecuta la fase de diagnostico.
4. Ejecuta la busqueda Tree of Thoughts.
5. Genera el plan de migracion.
6. Guarda resultados en `output/results_YYYYMMDD_HHMMSS.json`.
7. Guarda trazas en `output/trace_YYYYMMDD_HHMMSS.jsonl`.

## 5. Ejecutar la interfaz web con Streamlit

```bash
streamlit run app.py
```

Luego abrir en el navegador la URL que muestre Streamlit, normalmente:

`http://localhost:8501`

En la app:

1. Ingresa `GOOGLE_API_KEY` en la barra lateral.
2. Selecciona el modelo Gemini.
3. Pega una descripcion libre del monolito o sube un JSON.
4. Haz clic en `Analizar Sistema`.
5. Revisa las 3 fases y descarga el reporte final.

## 6. Ejecutar con un JSON propio

Tu archivo debe seguir la estructura de `MonolithDescription`.

Ejemplo:

```bash
python main.py ruta/a/tu_monolito.json
```

## 7. Archivos generados

- `output/results_*.json`: reporte completo del proceso
- `output/trace_*.jsonl`: trazabilidad detallada de prompts, respuestas y decisiones

## 8. Problemas comunes

### Falta API key

Si aparece un error indicando que falta `GOOGLE_API_KEY`, verifica:

- que exista el archivo `.env`, o
- que la variable de entorno este definida en tu sesion

### Dependencias no instaladas

Si falla un import como `google.generativeai`, `streamlit` o `rich`, ejecutar:

```bash
pip install -r requirements.txt
```

### Error de validacion del JSON

Si el input no coincide con el schema esperado:

- revisa nombres de campos
- revisa tipos de datos
- compara contra `examples/sample_monolith.json`

## 9. Comandos utiles

Ejecutar CLI:

```bash
python main.py examples/sample_monolith.json
```

Ejecutar Streamlit:

```bash
streamlit run app.py
```

Activar entorno virtual en Windows:

```bash
.venv\Scripts\Activate.ps1
```
