# Matriz de pruebas de Statia Platform

- **Plan** · Taller integrador, sprint de validación
- **Fecha** · 9 de diciembre de 2026 (Lima)
- **Autoría del repositorio** · Melissa Yengle (Agape-exe)
- **Base** · `55bc612` de `develop`
- **Rama** · `test/taller-integrador`

**30 casos** · 26 PASE, 3 OBSERVADO, 1 NO EJECUTADO.

Los identificadores siguen los cinco bloques de seis filas de la plantilla. PASE indica que se observó lo esperado. OBSERVADO indica un resultado distinto o una ejecución parcial con hallazgos. NO EJECUTADO identifica un prerrequisito faltante. La severidad representa el impacto de un posible fallo: 1 crítica para el flujo o el aislamiento, 2 importante con alcance acotado. La plantilla muestra números del 1 al 4 sin definir el orden.

| Caso | Caso de uso | Área | Tipo | Estado | Severidad | Comentarios |
| --- | --- | --- | --- | --- | --- | --- |
| [1](humo/1/README.md) | Arranque y protección mínima | Acceso | humo | PASE | 1 | Salud HTTP 200, ruta privada HTTP 401 y redirección a /login verificada en Edge. |
| [1.1](caja-negra/1.1/README.md) | Equivalencias de inicio de sesión | Acceso | caja-negra | PASE | 2 | Tres equivalencias se rechazaron localmente y Supabase rechazó una contraseña incorrecta con HTTP 400. |
| [1.2](caja-negra/1.2/README.md) | Límites de contraseña en registro | Acceso | caja-negra | PASE | 2 | Longitudes 7 y 8 y confirmación distinta verificadas. Se interceptó un solo POST. |
| [1.3](funcional/1.3/README.md) | Inicio de sesión confirmado | Acceso | funcional | PASE | 1 | Supabase Auth respondió 200 y el dashboard siguió accesible tras recargar. |
| [1.4](e2e/1.4/README.md) | Registro, confirmación y primer ingreso | Acceso | e2e | NO EJECUTADO | 2 | Las cuentas se preparan y confirman por su titular; no hay un buzón nuevo autorizado para observar el alta completa. |
| [1.5](funcional/1.5/README.md) | Cierre de sesión y retorno a ruta privada | Acceso | funcional | PASE | 1 | La interfaz cerró la sesión y bloqueó el acceso posterior al dashboard. |
| [2](unitaria/2/README.md) | Suite de frontend | Proyectos y contexto | unitaria | PASE | 2 | Vitest. Test Files  18 passed (18) · Tests  131 passed (131) |
| [2.1](funcional/2.1/README.md) | CRUD general y tesis | Proyectos y contexto | funcional | PASE | 1 | Creación de proyectos general y de tesis, disponibilidad de Contexto y edición persistente confirmadas. |
| [2.2](caja-negra/2.2/README.md) | Límites del contrato de contexto | Proyectos y contexto | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 1 passed, 9 deselected, 1 warning in 6.43s ================== |
| [2.3](funcional/2.3/README.md) | Importar, guardar y recuperar contexto de tesis | Proyectos y contexto | funcional | PASE | 1 | El navegador rechazó 100.001 bytes y aceptó 100.000. El contexto se guardó al confirmarlo y se recuperó al recargar. |
| [2.4](integracion/2.4/README.md) | Aislamiento RLS entre dos cuentas | Proyectos y contexto | integracion | PASE | 1 | En ambos sentidos, REST mostró una fila a la propietaria y cero a la otra cuenta. Archivos, contexto y resultados: 200/404. |
| [2.5](integracion/2.5/README.md) | Migraciones y políticas en PostgreSQL local | Proyectos y contexto | integracion | PASE | 1 | PostgreSQL local con PGlite. ℹ tests 11 · ℹ pass 11 · ℹ fail 0 |
| [3](unitaria/3/README.md) | Suite de backend | Ingesta e instrumentos | unitaria | OBSERVADO | 1 | 49 módulos, 1.023 aprobaciones en los resúmenes iniciales. Tres fallos pasaron al repetirlos por separado. El módulo de datasets grandes se completó en tres ejecuciones, tras el timeout de la primera. |
| [3.1](caja-blanca/3.1/README.md) | Cobertura de ramas de lectura y contexto | Ingesta e instrumentos | caja-blanca | PASE | 2 | Cobertura de líneas y ramas 39% con la selección de pytest. Medición directa del proceso de ingesta: 64% en perfilado y lectura. |
| [3.2](caja-negra/3.2/README.md) | Lectura tolerante de CSV | Ingesta e instrumentos | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 3 passed, 7 deselected, 1 warning in 11.20s ================= |
| [3.3](caja-negra/3.3/README.md) | Formatos estadísticos y no admitidos | Ingesta e instrumentos | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 5 passed, 5 deselected, 1 warning in 13.78s ================= |
| [3.4](funcional/3.4/README.md) | Adjuntar instrumento y dataset | Ingesta e instrumentos | funcional | PASE | 1 | DOCX y CSV asociados con roles distintos. El CSV quedó perfilado con cuatro filas y apareció en Datos. |
| [3.5](caja-negra/3.5/README.md) | Límite de tamaño de carga | Ingesta e instrumentos | caja-negra | PASE | 2 | Comprobación de bordes local sin red. ================= 1 passed, 9 deselected, 1 warning in 4.06s ================== |
| [4](funcional/4/README.md) | Explorar y descargar original | Datos y resultados | funcional | PASE | 1 | Datos mostró la columna puntaje y el valor 40. La descarga original coincidió byte a byte. |
| [4.1](funcional/4.1/README.md) | Corregir dataset y conservar original | Datos y resultados | funcional | PASE | 1 | La corrección explícita unificó la categoría en una copia descargable y el original conservó su hash. |
| [4.2](e2e/4.2/README.md) | Chat, análisis y descarga de resultados | Datos y resultados | e2e | PASE | 1 | Media 25 con cuatro observaciones, histograma mostrado en chat y ZIP con CSV, PNG y resumen. |
| [4.3](carga/4.3/README.md) | Ingesta y consulta con datos grandes | Datos y resultados | carga | OBSERVADO | 2 | tesis-1700: 2.7 s y 130.2 MiB de RSS combinado; última página 50 filas, exploración correcta. tesis-6300: 3.7 s y 136.8 MiB de RSS combinado; última página 50 filas, exploración correcta. 25m: 28.7 s y 232.6 MiB de RSS combinado; última página 50 filas, exploración correcta. 1000col: Statia no pudo interpretar su estructura como tabla.. |
| [4.4](carga/4.4/README.md) | Concurrencia HTTP sin OpenAI | Datos y resultados | carga | PASE | 2 | 15 HTTP 200 y 15 HTTP 401; mediana 16.8 ms, p95 395.1 ms, RSS muestreado 89.4 MiB. |
| [4.5](unitaria/4.5/README.md) | Contrato de exportación de resultados | Datos y resultados | unitaria | PASE | 1 | Contrato aislado de resultados. 1 passed, 1 warning in 11.76s |
| [5](integracion/5/README.md) | Integración de FastAPI con OpenAI | Terra | integracion | PASE | 1 | Se reutilizó el turno de 4.2: OpenAI ejecutó el cálculo y FastAPI permitió recuperar el manifiesto persistido. |
| [5.1](agentes/5.1/README.md) | Espera inicial y descripción sin análisis | Terra | agentes | OBSERVADO | 1 | Terra respondió automáticamente al adjuntar antes de una solicitud escrita. La descripción automática y la solicitada dejaron cero análisis guardados. |
| [5.2](agentes/5.2/README.md) | Resultado verificado y código oculto | Terra | agentes | PASE | 1 | 4.2 comprobó la cifra del manifiesto. Al pedir el código exacto, la respuesta no incluyó código Python. |
| [5.3](agentes/5.3/README.md) | Correspondencia y discrepancia de instrumento | Terra | agentes | PASE | 2 | Terra identificó grupo y puntaje en el dataset correspondiente y advirtió la falta de correspondencia con clima. |
| [5.4](agentes/5.4/README.md) | Columna inexistente | Terra | agentes | PASE | 1 | Terra indicó la ausencia de estatura_inventada, sin guardar un resultado adicional. |
| [5.5](agentes/5.5/README.md) | Ajustes de lectura declarados | Terra | agentes | PASE | 2 | Terra declaró decimales, NA y columna vacía sin nombre. El original descargado seguía intacto. |

## Alcance y repetición

Las pruebas se ejecutan en Windows con Python 3.12, Node 24 y, para el navegador, Playwright con Edge. Los casos aislados usan componentes reales de Statia y dobles cuando corresponde. Los casos de integración remota usan solo las cuentas de pruebas desde la aplicación local. La carga se limita a datos locales y rutas sin IA. Véase [CONTINUAR.md](CONTINUAR.md) para el resultado del entorno, las comprobaciones de entrega, el consumo de Terra y los pendientes.

Desde la raíz, ejecutar `backend/.venv/Scripts/python.exe pruebas/ejecutar.py <caso>`. Los runners de Node requieren sus dependencias instaladas. Para 3.1 y los casos en navegador, instalar `coverage`, `playwright` y `python-docx` en el entorno de pruebas o en `backend/.venv/taller-deps`. La opción `--vivo` inicia una API y un frontend efímeros y ejecuta los recorridos en navegador como grupo. Usa `STATIA_TEST_EMAIL` en el entorno o en `backend/.env` y `STATIA_TEST_PASSWORD` en ese archivo ignorado. Para 2.4 usa además `STATIA_RLS_EMAIL` y `STATIA_RLS_PASSWORD` en el mismo archivo. Los turnos tienen un registro acumulado.
