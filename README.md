# Statia Platform

Plataforma para analizar datos de tesis e investigaciones conversando en español. El asistente (Terra, de OpenAI) elige el análisis, lo ejecuta con Python en Code Interpreter y explica el resultado; las tablas y los gráficos salen de los cálculos guardados, nunca del texto del modelo.

## Qué hace cada sección

| Sección | Qué hace |
| --- | --- |
| **Asistente** | Chat para adjuntar datos e instrumentos, pedir análisis y ver tablas y gráficos en la respuesta. |
| **Contexto** | Solo en proyectos de tesis: metodología confirmada que orienta al asistente. |
| **Datos** | Archivos del proyecto, con exploración por columna y vista de registros. No usa IA. |
| **Corregir dataset** | Revisa un dataset y entrega una copia con las correcciones elegidas (en XLSX si el original es XLS, JSON, SAV o DTA). No guarda nada en el proyecto ni cambia el original. |
| **Resultados** | Análisis del chat agrupados por tipo, con filtros y descargas en CSV, PNG y ZIP. Los del motor anterior aparecen como «Análisis anteriores». |
| **Notebooks** | Código Python que se ejecutó en cada chat, de solo lectura, y su cuaderno `.ipynb` para repetirlo en Google Colab y comprobar si sale lo mismo. |

## Formatos

| Uso | Formatos |
| --- | --- |
| Datasets | CSV, TSV, XLSX, XLS, JSON, SAV (SPSS) y DTA (Stata) |
| Instrumentos | PDF, DOCX, XLS y XLSX, incluidos los formularios XLSForm de Kobo u ODK |

CSV y TSV se leen en UTF-8 (con o sin BOM), UTF-16 o Windows-1252/Latin-1, separados por comas, punto y coma, tabuladores o barras verticales, con títulos antes del encabezado, filas irregulares, filas o columnas vacías y coma decimal. Las columnas sin nombre, repetidas o demasiado largas reciben un nombre automático (`columna_1`, `edad (2)`…) en todos los formatos. Todo lo interpretado se avisa en Datos y en la primera descripción del chat; el original nunca cambia. Si Statia no sabe interpretar un CSV, TSV o JSON pero es seguro, lo guarda sin vista previa y el chat lo analiza desde el original. De SAV y DTA se usan las etiquetas y los valores perdidos declarados. Un Excel es instrumento si se adjunta con el clip cuando el chat pide el instrumento; en los demás casos es un dataset, aunque de un formulario XLSForm el chat usa también sus preguntas.

## Privacidad

**Los datos se envían a OpenAI.** Cuando necesita calcular, el chat envía cada archivo original de la conversación (datasets e instrumentos; los SAV, convertidos a XLSX) junto con una copia preparada de cada dataset, además de los mensajes, el texto de los instrumentos y el contexto de la tesis. «Corregir dataset» envía el archivo original. No subas datos que no puedas compartir con ese servicio. Los archivos y resultados guardados en Supabase son privados por usuario (RLS).

## Tecnologías

- `frontend/`: React, TypeScript, Vite, Tailwind CSS y Supabase JS (sesión y proyectos).
- `backend/`: FastAPI con Python 3.12, **un solo worker**. Usa el JWT del usuario, nunca `service_role`.
- `supabase/`: migraciones, RLS y pruebas locales con PGlite.

## Empezar (PowerShell)

Requisitos: Node.js 24, Python 3.12, un proyecto de Supabase con las [13 migraciones](docs/SETUP.md#1-supabase) y una clave de OpenAI con saldo.

```powershell
cd backend
py -3.12 -m venv .venv
./.venv/Scripts/python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env   # Completar Supabase y OpenAI
./.venv/Scripts/python -m uvicorn app.main:app
```

En otra terminal:

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local   # Completar URL y clave publicable
npm run dev
```

Abre `http://localhost:5173`. La API responde en `http://localhost:8000/health`.

## Comprobaciones

```powershell
cd frontend; npm test; npm run test:deployment; npm run typecheck; npm run lint; npm run format:check; npm run build
cd backend; ./.venv/Scripts/python scripts/check_analysis_quality.py; ./.venv/Scripts/python -m pytest -q
cd supabase; npm ci; npm test
```

## Documentación

Vigente: [configuración, límites y costos](docs/SETUP.md), [despliegue](docs/DEPLOYMENT.md) y [arquitectura](docs/ARCHITECTURE.md).

El [despliegue de `statia.me`](docs/DEPLOYMENT.md) usa GitHub Pages para `app.statia.me` y Heroku para `api.statia.me`. Pages publica al actualizar `develop`. El backend se publica desde esa rama mediante un flujo manual.

**Los demás informes de `docs/` son históricos**: describen sesiones anteriores (Gemini, planes y motor estadístico propio) y pueden no coincidir con el producto actual.

No versionar `.env`, `.env.local`, claves ni archivos de usuarios.
