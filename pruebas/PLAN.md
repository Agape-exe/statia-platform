# Plan de pruebas de Statia Platform

Plan de las pruebas sobre el despliegue (`https://app.statia.me` y `https://api.statia.me`) y en local/CI.

## Alcance y justificación

| Tipo | Requisito y atributo de calidad | Dónde y qué demuestra |
| --- | --- | --- |
| Funcional | Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad. | Navegador en `https://app.statia.me` para los flujos reales. Local/CI para provocar fallos de interfaz de forma controlada. Los casos y sus evidencias alimentan el Excel del curso. |
| Caja negra | Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores. | Navegador o `https://api.statia.me` para entradas sintéticas acotadas. Local/CI para límites que requieren parametrización o cargas innecesarias en producción. Registrar entrada, partición, respuesta y efectos observables. |
| Unitaria | Funciones y componentes de autenticación, perfilado, contexto, exportación y Notebooks. Corrección y mantenibilidad. | Local/CI, en `backend/tests/` y `frontend/src/test/`. Referenciar función bajo prueba, selección exacta, datos, aserciones y resultado esperado. |
| Caja blanca | Condiciones, rutas de error y flujos de lectores, configuración, sesión y exportación. Mantenibilidad y fiabilidad. | Local/CI. Selección fija, ramas verdaderas/falsas, líneas y ramas ejercitadas o pendientes por módulo. Los porcentajes indican su alcance y si incluyen procesos hijos. |
| Humo | Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad. | Comprobaciones cortas tras compilar o desplegar. Usar las URLs públicas para el despliegue y la configuración local para el caso aislado. |
| Integración | React, FastAPI, Supabase Auth/REST/Storage y Terra con Code Interpreter. Interoperabilidad, integridad y confidencialidad. | Despliegue para contratos entre servicios y persistencia real. Local/CI para migraciones y políticas con PostgreSQL/PGlite. Identificar el alcance de los dobles. |
| Agentes de IA | Objetivos, tareas, selección de herramientas, consistencia, límites y trazabilidad. | Terra real en el despliegue. Evaluar contra datos y manifiestos verificables, con un guion por escenario y una repetición de control. |
| E2E | Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad. | Navegador en el despliegue. Ejecutar el notebook en un entorno aislado fuera del servidor como parte de su recorrido. |
| Carga | Número de sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad. | Tráfico medido a FastAPI en el despliegue. Laboratorio local/CI para consumo de memoria y formatos extremos. |

La aplicación usa Supabase JS para sesión y proyectos, FastAPI con el JWT de la usuaria para operaciones privadas y un solo worker con tareas en memoria para ingesta y chat. Terra decide cuándo usar Code Interpreter. Los manifiestos verificados respaldan las tablas, los gráficos y las cifras. Los tests del motor anterior siguen aislados mediante `LEGACY_CHAT=true`. [Configuración](../docs/SETUP.md) · [Arquitectura](../docs/ARCHITECTURE.md) · [Despliegue](../docs/DEPLOYMENT.md)

## Casos

| Tipo | Despliegue | Local/CI | Total |
| --- | ---: | ---: | ---: |
| Humo | 8 | 1 | 9 |
| Caja negra | 16 | 3 | 19 |
| Funcional | 16 | 1 | 17 |
| E2E | 9 | 0 | 9 |
| Unitaria | 0 | 13 | 13 |
| Integración | 9 | 3 | 12 |
| Caja blanca | 0 | 11 | 11 |
| Carga | 3 | 3 | 6 |
| Agentes de IA | 8 | 0 | 8 |
| **Total** | **69** | **35** | **104** |

El detalle de cada caso está en su ficha y el estado de todos en el [índice](README.md).

## Un formato por caso

Ruta `pruebas/<tipo>/<id>/`. Toda ficha usa las mismas secciones.

| Archivo | Contenido |
| --- | --- |
| `README.md` | Objetivo y trazabilidad, entorno y precondiciones, escenario y entradas, procedimiento y comando, resultado esperado, riesgo y limpieza, resultado obtenido y evidencia. |
| `ejecutar.py` | Entrada única del caso. Desde la raíz: `backend/.venv/Scripts/python.exe pruebas/<tipo>/<id>/ejecutar.py`. |
| `resultado.json` | Estado, criterios, revisión probada, fecha, métricas y limpieza. |
| `consola.txt` | Comando, precondiciones, pasos, valores medidos y salida, sin cuerpos, cabeceras de sesión ni rutas privadas. |

`PASE` exige todos los criterios. `FALLA` registra al menos un criterio incumplido. `OBSERVADO` indica evidencia parcial. `NO EJECUTADO` señala un prerrequisito faltante.

## Carga en el despliegue

**30 sesiones simultáneas** es el objetivo para un aula de tesistas. `10` calibra el instrumento, `25` aproxima el uso esperado, `30` decide la aceptación y `50` mide el margen. La carga representa usuarios virtuales concurrentes de la **cuenta principal** que comparten su sesión, con proyectos y conversaciones de la campaña. La segunda cuenta queda reservada para aislamiento. Es un límite declarado: mide concurrencia de solicitudes con una sola identidad, no con cuentas distintas. Registrar cuántos usuarios virtuales se mantuvieron. Si la configuración real impide mantener el escalón, queda incompleto.

El tráfico concurrente del generador va exclusivamente a `https://api.statia.me`, con redirecciones externas deshabilitadas. No generar carga contra GitHub Pages, Supabase, Storage ni OpenAI directamente. FastAPI accede a sus dependencias como parte del producto. Usar pausas reproducibles de 8–12 s entre ciclos y desplazar el inicio por sesión para evitar ráfagas. Tope global propuesto de 8 solicitudes/s incluyendo seguimiento. Registrar tasa real, operaciones aplazadas y tareas pendientes.

| Escalón | Rampa y tramo estable | Carga adicional en el tramo estable |
| --- | --- | --- |
| 10 | 1 min de rampa, 5 min estables | 1 subida y 1 turno |
| 25 | 1 min de rampa, 5 min estables | 1 subida y 1 turno |
| 30 | 1 min de rampa, 5 min estables | 2 subidas y 2 turnos |
| 50 | 2 min de rampa, 5 min estables | 2 subidas y 2 turnos |

Cada sesión ejecuta al menos 12 ciclos completados por escalón, uno de lectura por ciclo. Fijar la secuencia con una semilla. Distribuir las lecturas en 40 % lista de archivos, 35 % página de hasta 20 registros del derivado, 15 % perfil y 10 % listado de Notebooks. Todas son consultas autenticadas con aserciones de contenido. Medir exploración inicial/repetida en una muestra separada etiquetada, con el mismo archivo e identificando el calentamiento. Las subidas son CSV sintéticos de hasta 100 KiB. Los turnos piden una media conocida sobre datasets previamente listos y se distribuyen en conversaciones distintas. Nunca más de dos ingestas y dos turnos en vuelo y en `10/25` como máximo uno de cada. Iniciar en momentos predefinidos, registrar `202` cuando corresponda y medir hasta el estado final con sondeo de al menos 5 s. Dejar hasta 2 min de drenaje y recuperación entre escalones. Escalar únicamente cuando se completen los trabajos pendientes.

Registrar cada muestra con escalón, operación, tiempo, clase de respuesta y aserción, sin cuerpos ni autorizaciones. Medir de inicio a respuesta completa para lecturas y de envío a resultado verificable para ingesta y chat. Reportar la latencia de aceptación y el sondeo aparte. `p50` es la mediana por rango y `p95` la latencia bajo la que cae al menos el 95 % de las muestras, usando rango ascendente `ceil(p × n)`. Publicar por escalón y tipo `n`, p50, p95, caudal, errores y máximo. Calcular los percentiles con lecturas exitosas y usar todos los intentos para la tasa de error. Para subidas y turnos de muestra pequeña, informar valores individuales y máximo, con p95 de lectura separado. Tasa de error = operaciones lógicas fallidas / iniciadas, incluyendo tiempo agotado, 429, 5xx, 401/403 inesperados, cuerpo incorrecto o trabajo sin completar. Los sondeos se cuentan en la tasa HTTP auxiliar y el trabajo lógico se cuenta una sola vez. Reportar tiempos de espera en el generador, disponibilidad, reinicios si se observan y señales agregadas disponibles. Marcar memoria o reinicios como no observables si no se tiene telemetría autorizada. Reservar el RSS para la evidencia de laboratorio.

**Criterios para aceptar 30.** Completar el tramo con las 30 sesiones, al menos 360 lecturas iniciadas y 12 ciclos completados por sesión. Exigir p50 global de lectura ≤ 800 ms, p95 de cada tipo de lectura ≤ 2.500 ms y tasa de error global de operaciones ≤ 1 %. El tramo debe acabar sin fugas, errores de integridad, reinicios observados o crecimiento sostenido de pendientes. Aplicar los mismos criterios operativos a 10 y 25 con el total de lecturas que corresponda a sus sesiones. Cada ingesta de muestra debe quedar lista en ≤ 45 s y cada turno entregar el resultado correcto en ≤ 120 s. Comparar el p95 y errores de cada minuto estable, y comprobar salud y latencia de control antes y después. Presentar `50` como prueba de margen con los mismos umbrales de comparación y registrar el resultado junto a la medición de `30`. Son umbrales académicos.

**Detención.** Cancelar nuevas operaciones de inmediato si se observa acceso indebido, daño a datos, alerta del servicio, reinicio o pérdida de control del inventario. Pausar ante un 429, falta de saldo o fallo de proveedor, dos sondas consecutivas de salud fallidas, o más de 2 % de fallos o p95 de lectura > 5 s en dos ventanas seguidas de 60 s (mínimo 30 lecturas por ventana). Interrumpir también ante el agotamiento de tiempos de ingesta/chat o del presupuesto previsto. Dejar drenar con sondeo acotado, guardar el log parcial y limpiar solo los recursos identificados. Si no pasa un escalón, no iniciar el siguiente. Cualquier repetición posterior lleva otro identificador de campaña y conserva el resultado previo en Git.

## Turnos, datos y limpieza

La campaña completa prevé 19 turnos de chat con Terra y 4 operaciones de corrección que usan OpenAI. [Turnos y contenedores](../docs/ARCHITECTURE.md#chat-con-terra-y-code-interpreter-vigente) · [Costos y configuración](../docs/SETUP.md#5-costos-aproximados-de-openai)

Las pruebas usan solo proyectos, conversaciones y archivos sintéticos, con nombres `QA-TALLER-<campaña>-<alias>`. Al terminar, incluso ante un fallo, se eliminan los proyectos creados, se verifica su ausencia por la API y se cierran las sesiones. Las cuentas quedan fuera de la limpieza.
