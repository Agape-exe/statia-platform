# Continuación de las pruebas de despliegue

## Estado al 14 de diciembre de 2026

| Sesión | Estado | Entrega |
| --- | --- | --- |
| 1 · Auditoría y diseño | Lista para revisión | [Plan](PLAN.md), clasificación de los 96 IDs históricos, ocho casos para Notebooks, protocolo de carga y presupuesto. |
| 2 · Preparación y ejecución | Pendiente de aprobación | Normalizar fichas, preparar los ejecutores y ejecutar los casos aprobados con evidencia por caso. |
| 3 · Informes y entrega | Pendiente de resultados | Conciliar evidencias, Excel, nueve informes y resumen técnico. |

Repositorio `C:\proyectos\statia-platform`, rama `test/pruebas-despliegue` desde `108606e`, cabeza de `develop` verificada con GitHub al iniciar. Trabajar sobre esa rama mediante la PR en borrador, con commits convencionales en español y metadatos de Melissa Yengle, cuenta de GitHub `Agape-exe`. Mantener la PR sin fusionar. El commit de planificación omite el CI automático para respetar el alcance de la sesión 1. Los checks se habilitan en la fase de ejecución mediante un nuevo commit con la aprobación de la usuaria. [Regla de GitHub Actions](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)

Esta sesión solo cambia `PLAN.md` y `CONTINUAR.md`. Pruebas, compilación, lint, TypeScript, llamadas al despliegue y comprobaciones de credenciales de la aplicación quedan pendientes. Los resultados, la limpieza y los turnos anteriores siguen consultables en [la revisión histórica de pruebas](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas). Los 96 pases allí registrados pertenecen a la campaña anterior.

## Cuentas y evidencias

- Usar solo las dos cuentas de `C:\proyectos\statia-platform\backend\.env`. Para la principal, usar `STATIA_TEST_EMAIL` y `STATIA_TEST_PASSWORD`. Para la segunda, reservada para aislamiento, usar `STATIA_RLS_EMAIL` y `STATIA_RLS_PASSWORD`. Mantener sus valores solo en memoria durante el uso. Si faltan o no son válidos, registrar el bloqueo con nombres de variables o alias. No crear cuentas, y mantener el caso histórico de alta `1.4` pendiente.
- Carga con sesiones reales de la cuenta principal. Preparar sesiones de forma escalonada por el flujo normal de Statia, medir solo en `https://api.statia.me` y registrar la concurrencia alcanzada. Usar `https://app.statia.me` para humo y recorridos de navegador. El generador evita tráfico directo a GitHub Pages, Supabase, Storage y OpenAI.
- No mostrar ni guardar contraseñas, tokens o correos. Excluir igualmente cabeceras de autorización, cookies, perfiles de navegador, HAR, URLs firmadas e identificadores privados de capturas, consolas, JSON, notebooks, informes y Excel. Revisar el diff y las evidencias antes de preparar cada commit.
- Producir una ficha, un resultado y una consola por ID. Preservar el estado de intentos previos en Git y enlazar su revisión. En recorridos compartidos, enlazar la ejecución productora. Un resultado con fallo se registra en cuanto haya evidencia suficiente. Si se interrumpe el ensayo, conservar su evidencia parcial y cómo quedó la limpieza.
- Limitar toda escritura a datos sintéticos inventariados de la campaña. Cerrar o descartar trabajos temporales y comprobar limpieza mediante los flujos de Statia y sus controles con la propietaria. Registrar el estado real y los remanentes. Los originales permanecen intactos. La corrección exige elección explícita y genera una copia.

## Sesión 2 · Preparar y ejecutar con aprobación

1. Revisar la aprobación y los umbrales. Registrar la revisión real de la web y API que atienden las URLs de Statia. Confirmar que Notebooks está publicado antes de sus casos de despliegue. Preparar el inventario y el manejo privado de sesiones.
2. Normalizar scripts, fichas y consumidores. Mantener IDs y alcances históricos. Añadir `4.19` a `4.26`, oráculos con datos sintéticos y un mecanismo de carga que haga cumplir los topes del plan. Documentar los casos que requieren un paso manual sin guardar sesiones.
3. Ejecutar unitarias, cobertura, lint, TypeScript, compilación y controles de despliegue en el orden del plan. Usar matrices de ejecución independientes para local/CI y despliegue. Dar prioridad a humo y aislamiento antes de la carga. Suspender el escalón siguiente si no pasa el anterior.
4. Usar el presupuesto del plan de 19 turnos de chat y 4 operaciones de corrección como máximo de la campaña. Registrar solicitudes observables, reutilizar la evidencia de análisis real y no insistir ante límites o saldo insuficiente. Cerrar inventario y limpieza antes de consolidar resultados.

## Sesión 3 · Conciliar y documentar

- Trabajar con los informes y `casos de prueba.xlsx` de `C:\Users\carlo\OneDrive\Escritorio\EntregablesTaller`. Mantener la plantilla del curso. Revisar sobre copias de trabajo antes de sustituir entregables. La copia de OneDrive\Escritorio\TesisAI y «Tesis Archivos» quedan fuera del trabajo.
- Cotejar el ejemplo del curso para caja negra. No estaba adjunto en esta sesión. Hasta obtenerlo, mantener explícito en el plan e informes que el formato se definió provisionalmente con entradas, particiones, oráculos y evidencias.
- Regenerar y revisar los informes por tipo, los casos funcionales del libro y el resumen técnico. Conciliar IDs, entornos, resultados esperados y observados, estado de cada caso, ejecuciones originales, versiones, percentiles, cobertura y conteo de turnos. Citar consola y resultado para cada afirmación. Señalar resultados pendientes y restricciones, incluida la concurrencia con una sola identidad.
