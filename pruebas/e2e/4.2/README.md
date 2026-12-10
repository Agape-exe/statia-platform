# 4.2 Chat, análisis y descarga de resultados

- **Tipo** · e2e
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Pedir descriptivos y un histograma sobre una columna con media conocida en navegador local, abrir Resultados y descargar ZIP.

## Salida esperada

La respuesta incluye tabla respaldada, media esperada e histograma. Resultados recupera el registro de la conversación y el ZIP contiene CSV, PNG y resumen.

## Resultado y estado final

**PASE** · Media 25 con cuatro observaciones, histograma mostrado en chat y ZIP con CSV, PNG y resumen.

[consola.txt](consola.txt) · [consola-tabla.txt](consola-tabla.txt) · [chat-analisis.png](chat-analisis.png) · [resultados-y-zip.png](resultados-y-zip.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
