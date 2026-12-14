# Publicar Statia en `statia.me`

GitHub Pages sirve `https://app.statia.me`, Heroku sirve `https://api.statia.me` y Supabase aloja las cuentas, la base de datos y los archivos privados. Los dos flujos publican desde `develop`, la rama predeterminada del repositorio.

## 1. Código y CI

- **Lo haces tú.** Revisa las validaciones del PR, fusiónalo en `develop` y comprueba que **Validaciones** vuelve a pasar. Desactiva la integración de Vercel del repositorio para detener sus publicaciones.
- **Lo hace el flujo.** **Publicar frontend en GitHub Pages** se ejecuta en cada push a `develop`. En la primera fusión fallará si todavía faltan variables o Pages está sin configurar. Ejecútalo de nuevo después del paso 5. Heroku se despliega únicamente cuando lanzas su flujo manual.

## 2. Supabase

- **Lo haces tú.** Confirma que estén aplicadas, en orden, las [migraciones 001 a 013](SETUP.md#1-supabase). Si usaste Supabase CLI, puedes consultar el registro con esta consulta de solo lectura en **SQL Editor**. Debe devolver las trece versiones.

  ```sql
  select version
  from supabase_migrations.schema_migrations
  where version between '202611150001' and '202612080013'
  order by version;
  ```

  Si aplicaste las migraciones desde SQL Editor, es posible que ese registro no exista o esté incompleto. Ejecuta [`supabase/checks/deployment.sql`](../supabase/checks/deployment.sql) para contrastar el esquema con los archivos y aplica solo las migraciones que falten. Comprueba RLS y que los buckets `project-files` y `analysis-results` tengan `public = false`. `project-files` debe admitir Parquet y los formatos de la 013.
- **Lo haces tú.** En **Authentication → URL Configuration**, fija **Site URL** en `https://app.statia.me` y añade `https://app.statia.me/dashboard` a **Redirect URLs**. Habilita correo y contraseña y anota el mínimo de contraseña. Si se registrarán varias personas, configura [SMTP propio](https://supabase.com/docs/guides/auth/auth-smtp) y prueba que llega la confirmación.

## 3. Heroku

- **Lo haces tú.** Crea una app **Cedar, Common Runtime**, con stack **Heroku-24** y buildpack `heroku/python`. Selecciona **Basic** (512 MB). Tras el primer despliegue, confirma en **Resources** que hay un único dyno `web`. `backend/Procfile` ejecuta `sh start.sh`, que escucha en el `PORT` asignado con un solo worker. `.python-version` solicita Python 3.12.
- **Lo haces tú.** En **Settings → Config Vars**, introduce los siguientes valores. Para OpenAI, crea una clave de producción con saldo y configura el límite mensual y las alertas en [Limits](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform).

  | Variable | Valor |
  | --- | --- |
  | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | URL y clave publicable del proyecto |
  | `OPENAI_API_KEY` | Clave privada de producción |
  | `OPENAI_TERRA_ENABLED` | `true` |
  | `ALLOWED_ORIGINS` | `https://app.statia.me` |
  | `MAX_FILE_BYTES` | `26214400` (25 MiB) |
  | `MAX_ROWS` | `200000` |
  | `MAX_COLUMNS` | `1000` |
  | `INGEST_WAIT_SECONDS` | `0` |
  | `HTTP_RESPONSE_TIMEOUT_SECONDS` | `25` |
  | `API_DOCS_ENABLED` | `false` |

- **Lo haces tú.** Guarda el nombre de la app como variable `HEROKU_APP_NAME` en GitHub → **Settings → Secrets and variables → Actions → Variables**. Guarda la clave de la API de Heroku como secreto del repositorio `HEROKU_API_KEY` en **Actions → Secrets**. En Heroku → **Settings → Domains**, añade `api.statia.me`, activa [Automatic Certificate Management](https://devcenter.heroku.com/articles/automated-certificate-management) y copia el destino DNS que muestra Heroku.
- **Lo haces tú.** En GitHub → **Actions → Publicar backend en Heroku → Run workflow**, selecciona `develop` tras comprobar la CI. Confirma que Heroku termina la compilación y que levanta `web` antes de habilitar Pages.
- **Lo hace el flujo.** `git subtree split` extrae el árbol y el historial de `backend` del commit seleccionado y hace un push normal a la rama `main` de **Heroku Git**. El autenticador de Git lee el secreto del entorno. Heroku instala los requisitos con su buildpack; `.python-version`, `requirements.txt` y `Procfile` quedan en la raíz recibida. Para diagnosticar un push rechazado por divergencia, revisa **Activity** y conserva un solo origen de despliegue.

## 4. GitHub Pages

- **Lo haces tú.** En **Settings → Pages → Build and deployment**, selecciona **GitHub Actions** y guarda `app.statia.me` como **Custom domain**. En **Settings → Environments → github-pages**, permite despliegues desde `develop`. La base de Vite es `/`. El artefacto contiene `CNAME` con `app.statia.me`, y Pages toma el dominio de la configuración del repositorio. [Dominios de GitHub Pages](https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site)
- **Lo haces tú.** Añade estas **variables del repositorio**, en **Settings → Secrets and variables → Actions → Variables**. Sus valores quedan incorporados al sitio público.

  | Variable | Valor |
  | --- | --- |
  | `VITE_SUPABASE_URL` | Origen HTTPS del proyecto, sin barra final |
  | `VITE_SUPABASE_PUBLISHABLE_KEY` | Clave publicable de Supabase |
  | `VITE_API_URL` | `https://api.statia.me` |
  | `VITE_AUTH_MIN_PASSWORD_LENGTH` | El mínimo configurado en Supabase, por ejemplo `8` |

- **Lo hace el flujo.** Compila con Node 24, comprueba las cuatro variables y publica `frontend/dist` con las acciones oficiales de Pages. `404.html` contiene la misma SPA que `index.html`. Una recarga de `/login`, `/dashboard` o cualquier ruta interna conserva ruta, consulta y fragmento para React Router. Pages puede responder HTTP 404 en esa primera navegación aunque la aplicación cargue correctamente.

## 5. DNS y HTTPS

- **Lo haces tú.** En Namecheap → **Domain List → Manage → Advanced DNS → Host Records**, añade estos dos registros. Si ya existe un registro para `app` o `api`, revisa su uso antes de reemplazarlo. Conserva los demás registros.

  | Tipo | Host | Destino |
  | --- | --- | --- |
  | CNAME | `app` | `agape-exe.github.io` |
  | CNAME | `api` | El destino exacto que aparece en Heroku → **Domains** |

- **Lo haces tú.** Espera la propagación y comprueba que Heroku muestra el certificado emitido. En GitHub → **Settings → Pages**, activa **Enforce HTTPS** cuando esté disponible. En **Actions → Publicar frontend en GitHub Pages → Run workflow**, selecciona `develop`. Repite este flujo cuando cambies una variable `VITE_*`.

## 6. Prueba desde la universidad

- **Lo haces tú.** Abre `https://api.statia.me/health` y comprueba HTTP 200 con `"status":"ok"`. Un `GET` a `/projects/<uuid>/files` sin sesión debe responder 401. Abre `https://app.statia.me`, recarga `/login` y, tras entrar, `/dashboard` y una pantalla interna de un proyecto.
- **Lo haces tú.** Registra una cuenta, confirma el correo, crea un proyecto y sube un dataset real autorizado. Sigue el estado hasta «Listo», abre el perfil de Datos y descarga el original. Pide un análisis en el chat, abre Resultados y descarga el ZIP. Repite con otra cuenta y comprueba el aislamiento entre ambas. Completa la validación del dyno con un CSV sintético de 25 MiB y 200 000 filas, observando los registros y memoria.

## 7. Operación y costos

- **Lo haces tú.** Vigila el saldo, el límite y las alertas de OpenAI. El [crédito estudiantil de Heroku](https://www.heroku.com/github-students/) es de USD 13 al mes durante 24 meses y [Basic](https://www.heroku.com/pricing/) cuesta alrededor de USD 7 al mes. Confirma la aplicación del crédito en **Billing** y comprueba en Namecheap el precio y la fecha de renovación de `statia.me` al terminar el primer año.
- **Lo haces tú.** Vigila H12 (primera respuesta del router), H15/H28 (conexión inactiva) y R14/R15 (memoria). La API intenta responder en 25 s con un error legible si Storage, una consulta, la preparación de un ZIP o el proceso de Datos se demoran. El reloj también incluye la recepción HTTP en la aplicación. La subida completa del original a Supabase ocurre antes de confirmar el archivo y después el navegador consulta el perfilado en segundo plano. Si se vence el plazo al subir, revisa la lista antes de volver a adjuntar. Algunos perfiles históricos de Excel y exploraciones con caché fría deben repetir trabajo y pueden alcanzar ese plazo. Mide desde la universidad, con el dyno real y con un archivo cercano al límite. [Router de Heroku](https://devcenter.heroku.com/articles/http-routing)
- **Lo haces tú.** Repite las mediciones con `python scripts/measure_large_datasets.py tesis-1700 tesis-6300 25m 1000col` desde `backend` en Linux con Python 3.12. Para los CSV de tesis en una máquina local, pasa `--csv /ruta/al/primero.csv --csv /ruta/al/segundo.csv`. El script usa procesos reales de ingesta y Datos y emite métricas agregadas. La barrera de 450 MiB para la API y el proceso de cálculo deja margen para un dyno Basic. El RSS del script mide su propio proceso padre, por lo que hay que vigilar también la memoria total del dyno, especialmente al cargar o descargar en paralelo. Los límites por archivo, filas, columnas y celdas se aplican conjuntamente.
- La prueba HTTP de esta sesión se hizo en Ubuntu 24.04 con Python 3.12 y almacenamiento local de prueba. El CSV sintético de 25 MiB y 200 000 filas recibió 201 en 0,2 s y el perfilado terminó unos 9 s después, con un pico combinado de 334 MiB. La exploración en frío respondió en 1,4 s, la descarga del original en 0,2 s y el ZIP con seis objetos de 4 MiB en 1,3 s. Los dos CSV sintéticos de 1 700 y 6 300 filas alcanzaron picos combinados de 227 y 232 MiB durante la ingesta. El caso de 1000 columnas por 5000 filas quedó sin vista previa en el proceso de ingesta. Los máximos de entrada no garantizan un perfil para toda combinación de filas y columnas. Quedan por medir los CSV reales de tesis, la latencia con Supabase y el consumo en el dyno Basic.
- **Lo haces tú.** Programa despliegues en momentos sin actividad. El disco del dyno guarda temporales y cachés que se recrean. Los originales, derivados y resultados persistentes están en Supabase. Un reinicio interrumpe turnos y perfiles en curso. Al consultar su estado, tras 90 s sin latido el cliente permite reintentar. Una revisión de «Corregir dataset» se vuelve a iniciar. Un corte abrupto entre una escritura a Storage y la actualización de sus metadatos puede dejar un objeto sin referencia. Reintentar la ingesta repone el derivado de esa tabla. Si quedan objetos sin referencia de subidas, gráficos o proyectos borrados, confirma que no estén en uso antes de eliminarlos desde **Storage**.
- **Lo haces tú.** Al terminar, deshabilita los flujos de publicación, despublica Pages, escala `web` a cero y retira los CNAME `app` y `api`. Revoca las claves de Heroku/OpenAI que usaba Statia. Revisa **Billing** y cualquier otro recurso de pago. Decide si conservas un respaldo de Supabase y si mantienes la renovación del dominio.

### Medir RSS en 4.4 y 4.17

1. En Heroku, abre la app de la API y verifica que el dyno `web` ejecuta la versión que se va a probar.
2. En **Settings → Config Vars**, añade `QA_MEMORY_LOGS` con valor `true`. Hazlo antes de la campaña y con el dyno sin trabajo. Guarda el cambio y espera a que `/health` responda 200.
3. En el equipo que ejecutará las pruebas, instala [Heroku CLI](https://devcenter.heroku.com/articles/heroku-cli) e inicia sesión con `heroku login`. Desde esa misma terminal PowerShell indica el nombre de la app con `$env:STATIA_QA_HEROKU_APP = 'nombre-de-la-app'`. El ejecutor comprueba que puede leer los logs de `web.1`.
4. Una vez autorizada la carga, el ejecutor busca una muestra de Uvicorn por cada solicitud de 4.4. Para 4.17 recoge el máximo de RSS muestreado de Uvicorn y sus descendientes por consulta. Los marcadores son aleatorios y se escriben en el log junto al RSS. La evidencia guarda los conteos y el máximo en bytes.
5. Al terminar, elimina `QA_MEMORY_LOGS` en **Settings → Config Vars** cuando el dyno esté libre.

La pestaña **Metrics** puede complementar la campaña con memoria del dyno y reinicios. En Cedar, `log-runtime-metrics` publica muestras cada 20 s aproximadamente, adecuadas para contrastar el escalonado de 4.16. Para activarlo, ejecuta `heroku labs:enable log-runtime-metrics --app $env:STATIA_QA_HEROKU_APP` y reinicia con `heroku restart --app $env:STATIA_QA_HEROKU_APP` antes de la campaña. [Métricas de la aplicación](https://devcenter.heroku.com/articles/metrics) · [Métricas de ejecución de dynos Cedar](https://devcenter.heroku.com/articles/log-runtime-metrics)

## Actualizar o volver atrás

- **Lo haces tú.** Aplica primero las nuevas migraciones compatibles y publica el backend cuando proceda. Coordina la fusión que publica el frontend con la disponibilidad del backend. Conserva el identificador del último release estable de Heroku y el commit estable del frontend.
- **Lo haces tú.** Si falla el backend, vuelve al release estable desde Heroku → **Activity → Rollback**. Revisa las variables y el estado de `/health`. Para el frontend, abre un PR de reversión a `develop` que conserve el flujo de Pages y su `CNAME`. Al fusionarlo, el flujo recompila y publica. Si las variables causaron el problema, restaura sus valores y ejecuta el flujo de Pages manualmente. Mantén las migraciones compatibles y conserva los datos persistentes.
