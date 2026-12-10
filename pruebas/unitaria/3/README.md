# 3 Suite de backend

- **Tipo** · unitaria
- **Área** · Ingesta e instrumentos
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Ejecutar toda la suite en una sola invocación de pytest en Windows, con el motor histórico habilitado para pruebas. Se retiraron los tres procesos de pytest que competían por recursos, se elevó a 90 minutos el límite para la suite completa y a un segundo el margen de la comprobación de cancelación HTTP. El margen anterior de 50 ms había provocado un 504 en `/health`.

## Salida esperada

La suite de backend termina sin fallos. Reportar diferencias Windows/Linux por separado.

## Resultado y estado final

**OBSERVADO** · Una sola ejecución en 53 min 57 s. La suite registró 942 aprobaciones, 76 fallos, 29 errores y una omisión declarada por falta de la evidencia privada `STATIA_WELCH_CSV`.

| Hallazgo original | Diagnóstico y repetición |
| --- | --- |
| `test_deployment.py::test_heroku_timeout_cancels_work_and_returns_a_cors_error` | `/health` excedía los 50 ms bajo carga. La prueba pasó con un segundo y la ruta lenta siguió devolviendo 504. |
| `test_excel_multihoja.py::test_six_products_generate_and_accept_without_correction_at_one_request_budget[sepal_length_cm-json]` | El primer barrido registró `PlanningError` de alcance cuantitativo. Pasó en la repetición y en la selección de los tres fallos originales. El registro previo no permite atribuir ese fallo a un límite concreto. |
| `test_hotfix_final.py::test_profile_selection_and_one_understanding_turn[xlsx-thesis]` | El primer barrido devolvió 422 al interpretar un XLSX. Pasó en la repetición y en la selección de los tres fallos originales. El registro previo no conserva la excepción que originó el 422. |
| `test_large_datasets.py` | El ejecutor anterior agotó sus 480 s por módulo. Ahora la suite terminó y este módulo mostró otros fallos: el motor archivado rechazó la configuración actual y el gráfico histórico recibió un `PathPatch`. |

El registro de la ejecución única muestra rechazos HTTP 413 por las barreras de memoria del ejecutor estadístico (320 MiB para el hijo y 450 MiB combinados). El registro no identifica cuál se alcanzó en cada rechazo. También aparecieron errores `PathPatch.get_ydata`. La ejecución de Terra simulada en el mismo intérprete activa `boxplot.patchartist` y la prueba histórica espera una línea. Una selección mínima reprodujo el fallo en ese orden. Los backends archivados rechazaron `max_rows=200000` y `max_columns=1000` porque sus topes eran 100000 y 300. Cinco variantes de Gemini recibieron 45 s de espera bajo una expectativa de 35 s. Subir el límite de tiempo no corrige esas diferencias de recursos, estado y configuración.

[Ejecución única](suite-completa.txt) · [Diagnóstico de la repetición](diagnostico-repeticion.txt) · [Consola inicial](consola.txt) · [Repeticiones iniciales](repeticiones.txt) · [Datasets grandes inicial](repeticion-datasets-grandes.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
