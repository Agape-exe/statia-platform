# Configuración

Esta guía describe el entorno local. La configuración de GitHub Pages, Heroku y los dominios está en [Despliegue](DEPLOYMENT.md).

## 1. Supabase

En **SQL Editor**, ejecutar completos y **en este orden** los archivos de `supabase/migrations`. Cada uno se aplica una sola vez; si el proyecto ya existe, aplicar solo los que falten.

| N.º | Archivo | Para qué sirve |
| --- | --- | --- |
| 001 | `202611150001_projects.sql` | Proyectos |
| 002 | `202611150002_chat.sql` | Conversaciones, archivos y bucket `project-files` |
| 003 | `202611150003_chat_titles.sql` | Títulos de conversaciones |
| 004 | `202611150004_analysis_results.sql` | Resultados anteriores y bucket `analysis-results` |
| 005 | `202611160005_chat_timeline.sql` | Orden de propuestas y mensajes |
| 006 | `202611160006_research_context.sql` | Contexto de tesis |
| 007 | `202611170007_assistant_providers.sql` | Proveedor por conversación |
| 008 | `202611170008_provider_rollback_guard.sql` | Protección de turnos; la exige el chat |
| 009 | `202611200009_instrument_docx.sql` | Instrumentos Word |
| 010 | `202612040010_terra_provider_message.sql` | Texto del aviso de Terra |
| 011 | `202612040011_derived_tables.sql` | Archivos de más de 10 MB y tablas derivadas |
| 012 | `202612070012_chat_analyses.sql` | Análisis del chat y sus gráficos |
| 013 | `202612080013_file_formats.sql` | Datasets TSV, XLS, SAV y DTA, e instrumentos en Excel |

Sin la 011, Storage rechaza archivos de más de 10 MB y las tablas derivadas (aviso `storage_mime` en los registros). Sin la 013, rechaza los formatos nuevos. Sin la 012, el chat no responde y Resultados avisa de que falta. `supabase/checks/deployment.sql` permite revisar tablas, políticas y buckets sin cambiar nada.

Los dos buckets deben seguir siendo privados y RLS activo: no desactivarlos para resolver errores.

En **Authentication** habilitar correo y contraseña. En **URL Configuration**: Site URL `http://localhost:5173` y Redirect URL `http://localhost:5173/dashboard`.

## 2. Variables de entorno

**`frontend/.env.local`** (públicas: nunca poner aquí claves privadas):

| Variable | Valor |
| --- | --- |
| `VITE_SUPABASE_URL` | URL del proyecto de Supabase |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | Clave publicable, nunca `service_role` |
| `VITE_API_URL` | `http://localhost:8000` en local |
| `VITE_AUTH_MIN_PASSWORD_LENGTH` | El mismo mínimo que en Supabase (8) |

**`backend/.env`**:

| Variable | Valor |
| --- | --- |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Los mismos que en el frontend |
| `ALLOWED_ORIGINS` | Orígenes exactos del frontend, separados por comas y sin barra final |
| `OPENAI_API_KEY` | Clave privada de OpenAI |
| `OPENAI_TERRA_ENABLED` | `true`; sin esto el chat y «Corregir dataset» no funcionan |
| `AI_REQUESTS_PER_MINUTE` | Solicitudes a OpenAI por minuto para toda la aplicación (20) |

Las demás tienen valores adecuados en `.env.example`. `GEMINI_*` ya no se usa. No definir `LEGACY_CHAT`: solo sirve para las pruebas del motor anterior. Si un `.env` antiguo conserva `MAX_FILE_BYTES=10485760`, `MAX_ROWS=20000` o `MAX_COLUMNS=120`, siguen vigentes esos topes: copiar los nuevos del ejemplo.

## 3. Arrancar

Comandos en el [README](../README.md#empezar-powershell). **Un solo worker**: los turnos del chat, las cargas y las revisiones de «Corregir dataset» viven en la memoria del proceso. Si la API se reinicia, el chat permite reintentar el turno y las revisiones en curso se pierden. Con `--reload`, guardar un archivo del backend también la reinicia.

En Linux, `cd backend` y `PORT=8000 sh start.sh` usan el mismo comando del `Procfile`. Para reproducir la configuración de Heroku, añade `INGEST_WAIT_SECONDS=0`, `HTTP_RESPONSE_TIMEOUT_SECONDS=25` y `API_DOCS_ENABLED=false`. `npm run build:production` exige las cuatro variables públicas de compilación, con orígenes HTTPS, y genera `dist/404.html` para Pages. `npm run dev` conserva la configuración local.

La API redirige HTTP a HTTPS (308) y envía `Strict-Transport-Security` cuando el proxy indica el protocolo mediante `X-Forwarded-Proto`, como hace Heroku; sin esa cabecera (desarrollo local y pruebas) no cambia nada y no requiere configuración. Tras desplegar, comprueba con `curl -sI http://api.statia.me/health` que devuelve `308` hacia `https://` y con `curl -sI https://api.statia.me/health` que incluye `strict-transport-security`.

## 4. Límites

| Qué | Límite |
| --- | --- |
| Archivo de datos | 25 MB (JSON: 10 MB) |
| Tabla u hoja | 200 000 filas y 1000 columnas |
| Libro de Excel | 30 hojas |
| Instrumento PDF, DOCX o Excel | 10 MB; un PDF escaneado se lee con OCR en el entorno de Python del chat |
| Texto de instrumentos que recibe el modelo | 80 000 caracteres por conversación; si no cabe, lee el archivo completo con Python |
| Archivos por conversación | 12 |
| Respuesta del chat | 15 minutos y hasta 12 análisis |
| Tabla de resultados | 200 filas y 30 columnas |
| Corregir dataset | Una revisión por usuario y seis a la vez; caduca a los 20 minutos sin actividad |

## 5. Costos aproximados de OpenAI

Estimados con datos sintéticos, sin contrastar con la factura. Revisar los precios vigentes.

| Uso | Costo |
| --- | --- |
| Pregunta sin cálculo | Menos de US$0,01 |
| Cada análisis | Cerca de US$0,01 en tokens |
| Contenedor de Python | US$0,03 por cada 20 minutos de uso; también al adjuntar un instrumento muy largo o escaneado |
| Una revisión en «Corregir dataset» | US$0,04 a US$0,05 |

Conviene fijar un límite mensual en la cuenta de OpenAI.

**Sin saldo**, el chat y «Corregir dataset» muestran «El servicio de análisis no tiene saldo disponible». El mensaje del chat se conserva y se puede reintentar después de recargar. Proyectos, Datos, Resultados, conversaciones guardadas y descargas siguen funcionando. Nunca se simula una respuesta.

## 6. Problemas frecuentes

- **«Conecta tu espacio»**: revisar `frontend/.env.local` y reiniciar Vite.
- **El registro no da acceso**: confirmar el correo y revisar las Redirect URLs.
- **Error de conexión con la API**: comprobar `/health`, `VITE_API_URL` y que `ALLOWED_ORIGINS` contenga el origen exacto.
- **Falta una migración**: el mensaje indica el archivo; aplicarlo en el mismo proyecto de la URL.
- **Terra deshabilitada o sin clave**: revisar `OPENAI_TERRA_ENABLED` y `OPENAI_API_KEY`, y reiniciar la API.
- **Un dataset aparece «sin vista previa»**: Statia no supo interpretar ese CSV, TSV o JSON como tabla (el motivo aparece en Datos); el chat lo analiza desde el original. Exportarlo de nuevo como CSV UTF-8 o XLSX devuelve la vista previa.
- **«No pude adjuntar el archivo original»** en el chat: tras tres intentos falló la descarga de Supabase o la subida a OpenAI, o un SAV era demasiado grande para convertirlo. Los análisis usan la copia preparada, con todas las filas y columnas.
- **«Tabla demasiado ancha para la vista previa»**: para CSV o TSV con al menos 1000 columnas y 5000 filas bajo el encabezado, Statia conserva el archivo original tras validar sus límites y registros. Datos permite descargarlo y Terra lo analiza desde ese archivo.
- **Objetos huérfanos en Storage**: eliminar un proyecto o una conversación desde Statia borra antes sus archivos, por lo que la API debe estar disponible y actualizada (publicarla antes o a la vez que el frontend). Los objetos que quedaron de proyectos o conversaciones borrados antes no se recuperan así: eliminarlos desde Storage, nunca desde `storage.objects`.
