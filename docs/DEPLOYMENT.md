# Despliegue

Tres piezas: **Supabase** (datos y cuentas), **backend** (FastAPI) y **frontend** (sitio estático). Ejemplo con el dominio `midominio.me`; sirve igual con `.tech`:

- Frontend: `https://app.midominio.me`
- Backend: `https://api.midominio.me`

## Antes de elegir el servidor del backend

- La red de la universidad bloquea las aplicaciones publicadas en Render. Un dominio propio solo lo resuelve si el bloqueo es por nombre y no por IP. **Probar `https://api.midominio.me/health` desde esa red antes de decidir**; si falla, usar otro proveedor.
- Requisitos: Linux, Python 3.12, HTTPS, proceso siempre activo, **una instancia y un worker**. No sirven las funciones sin servidor.
- Memoria: 512 MB es el mínimo con el que se calibraron los límites. Al cambiar de servidor, medir con `python scripts/measure_large_datasets.py`.
- Un plan gratuito que se suspende tarda en abrir y, si se reinicia, interrumpe los trabajos en curso.

## Lista ordenada

1. **Código.** Fusionar en `develop` y usar esa rama en ambos servicios.
2. **Supabase.** Aplicar en orden las migraciones que falten, hasta la 012 ([tabla](SETUP.md#1-supabase)). Comprobar que los dos buckets son privados.
3. **OpenAI.** Crear una clave para producción, cargar saldo y fijar un límite mensual.
4. **Backend.** Carpeta `backend`, instalación `pip install -r requirements.txt`, arranque `sh start.sh` (ya usa un worker) y comprobación `/health`. Variables:

   | Variable | Valor |
   | --- | --- |
   | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Las del proyecto; nunca `service_role` |
   | `OPENAI_API_KEY` | Clave de producción |
   | `OPENAI_TERRA_ENABLED` | `true` |
   | `ALLOWED_ORIGINS` | `https://app.midominio.me` |

   El resto usa los valores por defecto. `render.yaml` es una plantilla para Render.
5. **Dominio del backend.** Añadir `api.midominio.me` en el proveedor y crear en el DNS el registro que indique. Esperar el certificado y abrir `https://api.midominio.me/health`: debe responder `"status":"ok"`.
6. **Frontend.** En Vercel: carpeta `frontend`, framework Vite, Node 24; `vercel.json` ya define la compilación y las rutas. Variables: `VITE_SUPABASE_URL`, `VITE_SUPABASE_PUBLISHABLE_KEY`, `VITE_API_URL=https://api.midominio.me` y `VITE_AUTH_MIN_PASSWORD_LENGTH=8`. Cambiarlas exige volver a desplegar.
7. **Dominio del frontend.** Añadir `app.midominio.me` en Vercel y crear el registro DNS indicado.
8. **Cuentas.** En Supabase → Authentication → URL Configuration: Site URL `https://app.midominio.me` y Redirect URL `https://app.midominio.me/dashboard`. Para registrar a varias personas, configurar un SMTP propio: el correo incluido tiene un límite muy bajo.
9. **Comprobar.** Desde la red de la universidad: registrarse, crear un proyecto, subir un CSV, pedir un análisis, verlo en Resultados y descargar el ZIP. Repetir con otra cuenta y confirmar que no ve nada de la primera.

## Actualizar

Primero las migraciones nuevas, después el backend y al final el frontend. Desplegar el backend interrumpe las respuestas y revisiones en curso: hacerlo sin usuarios activos. Para volver atrás, desplegar un commit anterior; las migraciones no se revierten.

Límites, costos y qué ocurre sin saldo: [SETUP](SETUP.md#4-límites).
