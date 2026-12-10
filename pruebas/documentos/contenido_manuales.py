"""Contenido de los manuales de usuario y de despliegue de Statia."""

PENDIENTES = (
    ("D01", "Supabase · SQL Editor", "Resultado del chequeo de esquema o las 13 versiones del historial.", "Identificador y URL del proyecto, correo y otras consultas."),
    ("D02", "Supabase · Auth → URL Configuration", "Site URL de producción y Redirect URLs con /dashboard. Incluye la local autorizada si está configurada.", "Identificador del proyecto y otras URLs privadas."),
    ("D03", "Supabase · Storage → Buckets", "project-files y analysis-results marcados como privados.", "Objetos, usuarios, rutas internas y otros buckets."),
    ("D04", "Supabase · Auth → Sign In / Providers → Email", "Correo habilitado, confirmación y mínimo de contraseña.", "Correos, servidor SMTP, credenciales y otros valores SMTP."),
    ("D05", "Heroku · Settings → Config Vars", "Nombres de las variables de Statia.", "Todos los valores, claves y tokens."),
    ("D06", "Heroku · Resources", "Tipo Basic y un único proceso web en ejecución.", "Identificador interno, cuenta y facturación."),
    ("D07", "GitHub · Actions → Publicar backend en Heroku", "Ejecución exitosa en develop del flujo manual y sus trabajos.", "Correo y cualquier fragmento de log con credenciales."),
    ("D08", "Heroku · Settings → Domains", "api.statia.me y estado del certificado automático.", "Otros dominios e identificadores ajenos al registro."),
    ("D09", "GitHub · Settings → Pages", "Fuente GitHub Actions, app.statia.me y Enforce HTTPS.", "Correo, otros repositorios y datos del perfil."),
    ("D10", "GitHub · Settings → Secrets and variables → Actions", "Pestañas Variables y Secrets. Solo los nombres VITE_*, HEROKU_APP_NAME y HEROKU_API_KEY.", "Valores de las variables, usuarios y claves."),
    ("D11", "GitHub · Actions → Publicar frontend en GitHub Pages", "Ejecución exitosa de develop con los trabajos de compilación y despliegue.", "Correos y cualquier valor sensible de los logs."),
    ("D12", "Namecheap · statia.me → Advanced DNS", "Host Records con las dos filas CNAME, app y api, y sus destinos.", "Otras filas, usuario, correo y facturación."),
)


def pendientes(*ids):
    return tuple(
        ("nota", f"[CAPTURA PENDIENTE: {codigo} · {pantalla}]")
        for codigo, pantalla, _, _ in PENDIENTES if codigo in ids
    )


def lista_capturas(filas):
    return ("tabla", (("ID y pantalla", "Qué mostrar y qué tapar"), (2.02, 4.48), tuple(
        (f"{codigo} · {pantalla}", f"Mostrar. {vista}\nTapar. {ocultar}")
        for codigo, pantalla, vista, ocultar in filas
    )))


DESPLIEGUE = (
    ("Requisitos y arquitectura", (
        ("p", "Esta guía está dirigida a la persona que mantiene Statia. Reúne el arranque local, el orden de publicación y los pasos para validar, revertir o apagar el servicio."),
        ("tabla", (("Componente", "Función y ubicación"), (1.55, 4.95), (
            ("Frontend", "React, TypeScript y Vite. GitHub Pages sirve https://app.statia.me."),
            ("Backend", "FastAPI con Python 3.12 y un worker. Heroku sirve https://api.statia.me."),
            ("Supabase", "Autenticación por correo, PostgreSQL y almacenamiento privado protegido por RLS."),
            ("Namecheap", "DNS de statia.me para los subdominios app y api."),
            ("OpenAI", "Proveedor del chat y de Corregir dataset. Configura la clave únicamente en el backend."),
        ))),
        ("h", "Antes de empezar"),
        ("p", "Instala Git, Python 3.12 y Node.js 24. Para publicar se requiere acceso al repositorio, un proyecto de Supabase, una app de Heroku y acceso al DNS del dominio. Los flujos publican desde develop."),
        ("p", "Coordina la aplicación de migraciones compatibles, la publicación del backend y la compilación del frontend. Confirma primero la ejecución de Validaciones en GitHub Actions."),
    )),
    ("Migraciones de Supabase", (
        ("p", "Crea o selecciona el proyecto de Statia en Supabase. Aplica completos los archivos de supabase/migrations en SQL Editor y en el orden indicado. En un proyecto existente aplica únicamente los que falten."),
        ("tabla", (("N.º", "Migración", "Alcance"), (0.43, 3.58, 2.49), (
            ("001", "202611150001_projects.sql", "Proyectos"),
            ("002", "202611150002_chat.sql", "Chat, archivos y bucket privado"),
            ("003", "202611150003_chat_titles.sql", "Títulos de conversación"),
            ("004", "202611150004_analysis_results.sql", "Resultados y bucket privado"),
            ("005", "202611160005_chat_timeline.sql", "Orden de mensajes y propuestas"),
            ("006", "202611160006_research_context.sql", "Contexto de tesis"),
            ("007", "202611170007_assistant_providers.sql", "Proveedor por conversación"),
            ("008", "202611170008_provider_rollback_guard.sql", "Protección de turnos"),
            ("009", "202611200009_instrument_docx.sql", "Instrumentos DOCX"),
            ("010", "202612040010_terra_provider_message.sql", "Aviso de Terra"),
            ("011", "202612040011_derived_tables.sql", "Tablas derivadas y tamaño de Storage"),
            ("012", "202612070012_chat_analyses.sql", "Análisis del chat y gráficos"),
            ("013", "202612080013_file_formats.sql", "Formatos nuevos por rol"),
        ))),
        ("nota", "Si aplicaste con la CLI, verifica las 13 versiones en supabase_migrations.schema_migrations. Si usaste SQL Editor y falta ese historial, contrasta el esquema con supabase/checks/deployment.sql, que solo lee la configuración."),
        *pendientes("D01"),
    )),
    ("Autenticación y archivos privados", (
        ("p", "En Authentication, habilita acceso con correo y contraseña, fija el mínimo de contraseña y conserva la confirmación por correo. Configura SMTP propio si se registrarán varias personas."),
        ("tabla", (("Entorno", "Site URL", "Redirect URL exacta"), (1.45, 1.9, 3.15), (
            ("Producción", "https://app.statia.me", "https://app.statia.me/dashboard"),
            ("Proyecto de desarrollo", "http://localhost:5173", "http://localhost:5173/dashboard"),
        ))),
        ("p", "El registro pide ${origen}/dashboard. Añade esa URL exacta a Redirect URLs. Si usas otro puerto o 127.0.0.1, registra el origen real seguido de /dashboard. Si compartes Supabase con producción, conserva su Site URL y añade solo las rutas locales autorizadas."),
        ("h", "Almacenamiento y políticas"),
        ("p", "Comprueba que RLS siga activa y que project-files y analysis-results sean privados. project-files admite Parquet y los tipos de la 013. El frontend usa la clave publicable y las rutas privadas de la API operan con el JWT de la persona autenticada."),
        *pendientes("D02", "D03", "D04"),
    )),
    ("Instalación local en Windows", (
        ("p", "Usa dos terminales de PowerShell en la raíz del repositorio. Completa los archivos de entorno antes de arrancar cada proceso."),
        ("h", "Terminal del backend"),
        ("codigo", "cd backend\npy -3.12 -m venv .venv\n.\\.venv\\Scripts\\python.exe -m pip install -r requirements-dev.txt\nCopy-Item .env.example .env"),
        ("p", "En backend/.env configura SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY y ALLOWED_ORIGINS. Para habilitar chat y corrección configura OPENAI_TERRA_ENABLED y OPENAI_API_KEY. AI_REQUESTS_PER_MINUTE controla la tasa de solicitudes al proveedor."),
        ("codigo", ".\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8000"),
        ("h", "Terminal del frontend"),
        ("codigo", "cd frontend\nnpm ci\nCopy-Item .env.example .env.local"),
        ("p", "En frontend/.env.local configura VITE_SUPABASE_URL y VITE_SUPABASE_PUBLISHABLE_KEY del mismo proyecto, VITE_API_URL con el origen de la API y VITE_AUTH_MIN_PASSWORD_LENGTH con el mínimo de Supabase. Mantén los dos archivos de entorno fuera de Git."),
        ("codigo", "npm run dev"),
        ("p", "Abre http://localhost:5173. Si cambias un puerto, ajusta VITE_API_URL, ALLOWED_ORIGINS y la Redirect URL de Auth que corresponda. Ejecuta un solo worker de FastAPI."),
    )),
    ("Configuración de Heroku", (
        ("p", "Crea o selecciona una app Cedar de Common Runtime en Heroku. Usa el stack Heroku-24 y el buildpack heroku/python. Statia está documentada con un dyno Basic de 512 MB."),
        ("tabla", (("Variable en Heroku", "Uso"), (3.15, 3.35), (
            ("SUPABASE_URL y SUPABASE_PUBLISHABLE_KEY", "Proyecto de Supabase y clave publicable."),
            ("OPENAI_API_KEY y OPENAI_TERRA_ENABLED", "Credencial privada del proveedor y activación de Terra."),
            ("ALLOWED_ORIGINS", "Origen HTTPS exacto de GitHub Pages."),
            ("MAX_FILE_BYTES, MAX_ROWS y MAX_COLUMNS", "Topes de 25 MiB, 200 000 filas y 1 000 columnas."),
            ("INGEST_WAIT_SECONDS", "Usa 0 para responder sin esperar al perfilado."),
            ("HTTP_RESPONSE_TIMEOUT_SECONDS", "Usa 25 para dejar margen al router de Heroku."),
            ("API_DOCS_ENABLED", "Deshabilita la documentación interactiva en producción."),
        ))),
        ("p", "En Settings → Config Vars registra los valores de configuración. Tras el primer despliegue, en Resources confirma que haya un único dyno web. El Procfile llama a start.sh, que escucha en el puerto asignado por Heroku."),
        *pendientes("D05", "D06"),
    )),
    ("Publicación del backend", (
        ("p", "El flujo manual Publicar backend en Heroku está definido en .github/workflows/heroku.yml."),
        ("pasos", (
            "En Settings → Secrets and variables → Actions, añade HEROKU_APP_NAME en Variables y HEROKU_API_KEY en Secrets.",
            "Confirma que Validaciones pasó en develop. En Actions, elige Publicar backend en Heroku → Run workflow → develop.",
            "Comprueba que el trabajo termine. El flujo extrae backend con git subtree split y publica ese árbol en Heroku Git. Revisa el release en Activity y el proceso web en Resources.",
            "En Heroku → Settings → Domains, añade api.statia.me, habilita Automatic Certificate Management y guarda el destino DNS.",
        )),
        *pendientes("D07", "D08"),
    )),
    ("Publicación del frontend", (
        ("p", "En Settings → Pages, selecciona GitHub Actions como fuente y app.statia.me como dominio. En Settings → Environments → github-pages permite despliegues desde develop."),
        ("tabla", (("Variable en GitHub Actions", "Origen del valor"), (3.15, 3.35), (
            ("VITE_SUPABASE_URL", "Origen HTTPS de Supabase, sin barra final."),
            ("VITE_SUPABASE_PUBLISHABLE_KEY", "Clave publicable del proyecto."),
            ("VITE_API_URL", "Origen HTTPS de la API en producción."),
            ("VITE_AUTH_MIN_PASSWORD_LENGTH", "Mínimo de contraseña configurado en Auth."),
        ))),
        ("p", "El flujo Publicar frontend en GitHub Pages (.github/workflows/pages.yml) se ejecuta con cada push a develop. También puedes usar Run workflow desde develop al cambiar variables VITE_*."),
        ("p", "El artefacto frontend/dist incluye CNAME con app.statia.me. Con GitHub Actions, Pages toma el dominio del panel. El flujo genera 404.html desde index.html para que las rutas internas sigan abriendo al recargar."),
        *pendientes("D09", "D10", "D11"),
    )),
    ("DNS y HTTPS", (
        ("p", "En Namecheap, abre Domain List → Manage junto a statia.me → Advanced DNS → Host Records. Conserva los registros ajenos a Statia."),
        ("tabla", (("Tipo", "Host", "Destino"), (0.9, 0.8, 4.8), (
            ("CNAME", "app", "agape-exe.github.io"),
            ("CNAME", "api", "Destino exacto de Heroku en Settings → Domains."),
        ))),
        ("pasos", (
            "Si existe un registro de app o api, revisa su uso y sustituye solo el que corresponda a Statia.",
            "Espera la propagación. Confirma que Heroku haya emitido el certificado y activa Enforce HTTPS en Settings → Pages cuando esté disponible.",
            "Valida HTTPS en ambos dominios y comprueba que la app puede contactar con la API.",
        )),
        *pendientes("D12"),
    )),
    ("Comprobaciones del servicio", (
        ("p", "Valida el entorno local antes de publicar. Repite las comprobaciones con los dominios tras la publicación y guarda el resultado del flujo y del release."),
        ("tabla", (("Comprobación", "Resultado esperado"), (1.6, 4.9), (
            ("API local", "GET http://localhost:8000/health devuelve HTTP 200 y status ok."),
            ("API publicada", "GET https://api.statia.me/health devuelve HTTP 200 y status ok."),
            ("Ruta privada", "GET /projects/<uuid>/files sin sesión devuelve HTTP 401."),
            ("Acceso publicado", "Abre https://app.statia.me, entra con una cuenta confirmada y recarga /dashboard y una ruta del proyecto. Pages puede servir el fallback con HTTP 404 mientras React abre la pantalla."),
            ("Aislamiento", "Otra cuenta no puede abrir el proyecto ni descargar sus archivos."),
            ("Recorrido completo", "Verifica registro, confirmación, carga, Datos y descarga original. Con cuota y archivos autorizados, verifica chat y ZIP de Resultados."),
        ))),
        ("figura", (1, "Formulario de inicio de sesión de Statia en local", "acceso", "humo/1/acceso-local.png", 3.45)),
    )),
    ("Reversión y apagado", (
        ("p", "Antes de actualizar, guarda el número del release estable de Heroku y el commit estable del frontend. Coordina los cambios para evitar interrumpir turnos o revisiones."),
        ("h", "Volver a una versión estable"),
        ("pasos", (
            "En Heroku → Activity, revierte al release estable. Si cambió la configuración, revisa las variables. Comprueba /health y el inicio de sesión.",
            "Para el frontend, abre un PR de reversión a develop y conserva el flujo de Pages y CNAME. Después de la revisión y fusión, el flujo recompila. Si el problema está en VITE_*, restaura la configuración y vuelve a lanzar el flujo.",
            "Conserva los datos de Supabase. Antes de tocar el esquema, confirma compatibilidad con la revisión anterior y disponibilidad de un respaldo.",
        )),
        ("h", "Apagar el servicio"),
        ("pasos", (
            "Deshabilita los flujos de publicación y despublica GitHub Pages.",
            "Escala web a cero en Heroku. Retira los CNAME app y api en Namecheap.",
            "Revoca las claves dedicadas de Heroku y OpenAI. Revisa los recursos facturables y la renovación del dominio. Decide qué respaldos de Supabase conservar antes de retirar el servicio de datos.",
        )),
    )),
    ("Anexo de capturas de Supabase y Heroku", (
        ("p", "La mantenedora puede aportar estas capturas desde sus cuentas. Recorta cada panel a la información indicada y cubre los datos privados con una máscara opaca antes de compartirlos."),
        lista_capturas(PENDIENTES[:6]),
    )),
    ("Anexo de capturas de publicación y DNS", (
        lista_capturas(PENDIENTES[6:]),
    )),
    ("Referencias de operación", (
        ("p", "En el repositorio, consulta docs/SETUP.md para el entorno local, docs/DEPLOYMENT.md para producción, docs/ARCHITECTURE.md para la arquitectura y supabase/checks/deployment.sql para verificar el esquema."),
        ("h", "Documentación de los servicios"),
        ("p", "Supabase · URLs de redirección\nhttps://supabase.com/docs/guides/auth/redirect-urls"),
        ("p", "Heroku · Releases y reversión\nhttps://devcenter.heroku.com/articles/releases"),
        ("p", "Heroku · Certificados automáticos\nhttps://devcenter.heroku.com/articles/automated-certificate-management"),
        ("p", "GitHub Pages · Dominios personalizados\nhttps://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site"),
        ("p", "Namecheap · Configuración del CNAME\nhttps://www.namecheap.com/support/knowledgebase/article.aspx/9646/2237/how-to-create-a-cname-record-for-your-domain/"),
    )),
)

USUARIO = (
    ("Crear una cuenta", (
        ("p", "Con una cuenta de Statia puedes crear proyectos privados, consultar tus archivos y recuperar los análisis que guardes."),
        ("pasos", (
            "En la pantalla de acceso, selecciona Crea una cuenta.",
            "Escribe tu correo y una contraseña que cumpla el mínimo del formulario. Confírmala y pulsa Crear cuenta.",
            "Abre el enlace del correo de confirmación. Si no llega, revisa el correo no deseado. Una vez confirmado, vuelve a iniciar sesión si la aplicación te lo pide.",
        )),
        ("figura", (1, "Formulario de registro", "registro", "e2e/1.4/1_formulario.png")),
    )),
    ("Iniciar y cerrar sesión", (
        ("pasos", (
            "En el formulario de acceso, escribe tu correo confirmado y tu contraseña. Pulsa Iniciar sesión. Se abre Mis proyectos.",
            "Cuando termines, usa Cerrar sesión en el menú lateral. Statia vuelve al formulario de acceso. Los proyectos guardados seguirán disponibles en el siguiente ingreso.",
        )),
        ("figura", (2, "Pantalla de acceso tras cerrar sesión", "sesion-cerrada", "funcional/1.5/cierre-de-sesion.png")),
    )),
    ("Trabajar con proyectos", (
        ("p", "Usa un proyecto general para trabajar directamente con datos. Elige un proyecto de tesis para incorporar un contexto de investigación."),
        ("pasos", (
            "En Mis proyectos, elige Nuevo proyecto o Crear mi primer proyecto.",
            "Escribe un nombre, elige General o Tesis y añade una descripción opcional. Pulsa Crear proyecto.",
            "Regresa al panel para abrir, editar o eliminar un proyecto. Descarga los archivos que quieras conservar antes de eliminarlo.",
        )),
        ("figura", (3, "Proyectos general y de tesis en el panel", "proyectos", "funcional/2.1/proyectos-guardados.png")),
    )),
    ("Confirmar el contexto de tesis", (
        ("p", "Abre Contexto en un proyecto de tesis. Completa el formulario manualmente o importa un JSON con el esquema de Statia y hasta 100 KB."),
        ("pasos", (
            "Completa el título, el objetivo y los campos de metodología, hipótesis o variables que conozcas.",
            "Pulsa Revisar antes de guardar. Corrige el borrador si hace falta y selecciona Confirmar y guardar contexto.",
            "Continúa en Asistente. Si cambias el contexto, la revisión nueva se aplica a las consultas siguientes. Los resultados históricos conservan su contexto.",
        )),
        ("figura", (4, "Revisión del contexto antes de confirmarlo", None, "funcional/2.3/revisar-contexto.png")),
    )),
    ("Adjuntar un instrumento y un dataset", (
        ("p", "El instrumento explica cómo se midieron las variables. El dataset contiene los registros. Puedes trabajar con un dataset aunque todavía no tengas un instrumento."),
        ("pasos", (
            "En Asistente, sigue las preguntas iniciales. Si en un proyecto de tesis se pide un instrumento, elige adjuntarlo o continuar sin él.",
            "Usa el clip para seleccionar cada archivo. Un XLS o XLSX cuenta como instrumento cuando el asistente lo pide. En el paso de datos se recibe como dataset.",
            "Espera a que termine la carga. Si en Datos aparece «Sin vista previa», consulta el motivo. Cuando Statia logra conservar el original de forma segura, el chat puede trabajar a partir de él.",
        )),
        ("figura", (5, "Instrumento y dataset adjuntos con la descripción inicial", None, "agentes/5.1/descripcion-sin-calculo.png")),
    )),
    ("Consultar y analizar con Terra", (
        ("p", "Al adjuntar datos, Terra describe qué recibió y pregunta qué análisis quieres. Esta descripción consume un turno de OpenAI y deja la conversación sin análisis guardados."),
        ("pasos", (
            "Escribe qué variables, filtros y salida quieres. Por ejemplo, pide una tabla de frecuencias por grupo.",
            "Si Terra necesita precisar la pregunta, indica la población, las variables o el tipo de comparación. Espera a que finalice el turno.",
            "Revisa la explicación y las salidas del chat. Los análisis guardados también quedan en Resultados.",
        )),
        ("figura", (6, "Respuesta con una tabla de análisis en el chat", None, "e2e/4.2/chat-analisis.png")),
    )),
    ("Explorar el módulo Datos", (
        ("p", "Abre Datos para consultar los archivos del proyecto y ver cómo Statia interpretó las tablas."),
        ("pasos", (
            "Busca el archivo por nombre y selecciona Ver datos. En libros de Excel puedes cambiar de hoja.",
            "Revisa el perfil, las columnas y los registros. Consulta los ajustes de lectura, las etiquetas y los valores perdidos declarados cuando estén disponibles.",
            "Pulsa Descargar original para obtener el mismo archivo que adjuntaste. Los ajustes de lectura preservan los bytes del original.",
        )),
        ("figura", (7, "Vista de datos y registros de un archivo", None, "funcional/4/datos-y-registros.png")),
    )),
    ("Revisar un dataset antes de corregirlo", (
        ("p", "Corregir dataset envía a OpenAI el archivo original para preparar una revisión. Usa archivos que estés autorizada a compartir con ese servicio."),
        ("pasos", (
            "Abre Corregir dataset desde el proyecto y elige el archivo. Espera el diagnóstico.",
            "Lee las categorías, celdas o valores que Statia propone revisar. Comprueba las decisiones con la codificación original.",
            "Marca las correcciones que apruebes. Puedes cancelar y dejar el archivo intacto. La revisión caduca tras 20 minutos sin actividad.",
        )),
        ("figura", (8, "Diagnóstico de un archivo SPSS antes de elegir cambios", None, "e2e/4.13/diagnostico-sav.png")),
    )),
    ("Guardar una copia corregida", (
        ("p", "Tras revisar las opciones, pulsa Corregir. Statia prepara un archivo nuevo con los cambios elegidos y conserva intacto el original."),
        ("pasos", (
            "Selecciona Descargar archivo corregido. Si está disponible, descarga también la lista de cambios.",
            "Abre la copia y comprueba las filas afectadas, las columnas y los valores ausentes. En un XLSX como el del ejemplo SAV, revisa las hojas Datos y Etiquetas.",
            "Adjunta la copia en el chat si quieres usarla en una consulta posterior.",
        )),
        ("figura", (9, "Copia corregida disponible para descargar", None, "e2e/4.13/copia-xlsx-disponible.png")),
    )),
    ("Consultar y descargar resultados", (
        ("p", "Resultados reúne los análisis guardados del proyecto. Puedes volver a ellos después de cerrar el chat."),
        ("pasos", (
            "Abre Resultados. Si hay varios chats, usa el filtro por conversación. Selecciona el análisis para ver las tablas y los gráficos.",
            "Abre la conversación vinculada si necesitas consultar la solicitud que generó el resultado.",
            "Pulsa la opción de descarga del ZIP. Ábrelo y comprueba el resumen y los recursos del análisis.",
        )),
        ("figura", (10, "Resultado filtrado por conversación y descarga del ZIP", None, "funcional/4.12/filtro-tras-recargar.png")),
    )),
    ("Anexo de formatos y límites", (
        ("p", "Los topes se aplican en conjunto. Un archivo muy ancho puede superar el límite de la vista previa aun dentro de los máximos de filas y columnas."),
        ("tabla", (("Entrada o salida", "Formatos y límites"), (1.75, 4.75), (
            ("Dataset", "CSV, TSV, XLSX, XLS, JSON, SAV (SPSS) y DTA (Stata). Hasta 25 MiB por archivo. JSON admite hasta 10 MiB."),
            ("Tablas y libros", "200 000 filas y 1 000 columnas por tabla u hoja. Hasta 30 hojas por libro."),
            ("Instrumento", "PDF, DOCX, XLSX o XLS, incluidos XLSForm de Kobo u ODK. Hasta 10 MiB y sin OCR. Hasta 80 000 caracteres de texto de instrumentos por conversación."),
            ("Conversación", "Hasta 12 archivos. Cada respuesta admite un máximo de 15 minutos y 12 análisis."),
            ("Tabla de resultados", "Hasta 200 filas y 30 columnas."),
            ("Revisión de dataset", "Una activa por usuario. Caduca tras 20 minutos sin actividad."),
        ))),
        ("h", "Archivos y privacidad"),
        ("p", "Los archivos del proyecto son privados. El chat puede enviar a OpenAI originales, copias preparadas, mensajes y contexto de tesis. Comparte solo datos para los que tengas autorización."),
        ("nota", "Fuentes internas · README.md, docs/SETUP.md y docs/ARCHITECTURE.md. Las figuras proceden de Statia local y de su registro de pruebas enmascarado."),
    )),
)
