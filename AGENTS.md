# Convenciones de Statia Platform

- Trabajar en una rama de funcionalidad desde `develop` actualizado. Nunca desarrollar directamente en `main` o `develop`.
- Conventional Commits en español, metadatos auténticos y commits por bloques funcionales. No añadir coautores artificiales, colaboradores ni fusionar PR automáticamente.
- Frontend: React + TypeScript estricto, presentación en componentes/páginas, acceso a datos en `services`, clientes en `lib`. Interfaz y errores en español; estados de carga, vacío y fallo explícitos.
- Supabase JS gestiona Auth y CRUD de proyectos. La seguridad depende de RLS, nunca solo de filtros del navegador. No usar `service_role` en frontend.
- FastAPI: configuración y sesión en `core`, rutas en `api`, contratos en `models`, perfilado/proveedor/persistencia en `services`. No duplicar el CRUD de proyectos. Rutas privadas validan el token con Supabase Auth y acceden a REST/Storage con el JWT del usuario y clave publicable; sin credenciales administrativas.
- Mantener arquitectura modular sin carpetas o capas vacías. No adelantar IA, datasets, análisis ni otras funcionalidades fuera de la sesión autorizada.
- Nunca versionar secretos, `.env`, credenciales de prueba reales o archivos de usuarios. Solo `.env.example` con valores vacíos o públicos de ejemplo.
- Ejecutar las comprobaciones relevantes; no inventar resultados ni presentar mocks como integración real. Documentar las validaciones externas pendientes.
- El chat usa Terra (OpenAI) con Code Interpreter: el modelo elige y ejecuta los análisis. Las tablas y gráficos salen de los manifiestos que escribe el módulo verificado (`chat_functions.py`) y valida el servidor, nunca del texto del modelo; las cifras del texto deben constar en ellos, en el contexto o en los mensajes. Sin Terra configurada, informar el problema sin respuestas simuladas. Mantener originales privados e intactos; no limpiar ni imputar datos automáticamente.
- El código de los análisis solo se ve en «Notebooks»; el chat y Resultados nunca lo devuelven, y el servidor no lo ejecuta. El notebook repite el código sin cambiarlo, no lleva tablas ni gráficos guardados, datos, claves ni enlaces, y no explica ni compara nada: eso se comprueba en las pruebas. Un cambio en los módulos que embebe (`notebooks.support`) debe seguir funcionando fuera del servidor.
- El motor de planes y Gemini quedan inactivos como registro histórico: no borrar su código ni sus datos, ni volver a ofrecerlos. Sus pruebas corren con `LEGACY_CHAT=true` (`backend/tests/conftest.py`).
- La usuaria autoriza enviar los archivos originales a OpenAI en «Corregir dataset» y en el chat con Code Interpreter. La limpieza de datos solo ocurre por elección explícita del usuario y produce un archivo nuevo; el original nunca se modifica.
- Antes de entregar: revisar diff, secretos, pruebas, TypeScript, lint y compilación. Consultar `docs/SETUP.md` y `docs/ARCHITECTURE.md`.
