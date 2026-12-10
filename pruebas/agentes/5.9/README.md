# 5.9 Gráfico verificado y recuperable

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

En un proyecto general y una conversación nueva con coma_decimal.csv, solicitar una tabla de descriptivos y un histograma PNG de peso para los identificadores 0, 1 y 2.

## Salida esperada

El manifiesto guarda la tabla y el histograma del subconjunto. El PNG carga en el chat y en Resultados, y se recupera del ZIP.

## Resultado y estado final

**PASE** · La tabla con n=3 y media 61,5 y el histograma figuran en el manifiesto. El PNG cargó en Chat y Resultados y abrió desde el ZIP.

[consola.txt](consola.txt) · [observacion.png](observacion.png) · [seguimiento.txt](seguimiento.txt) · [histograma-en-chat.png](histograma-en-chat.png) · [histograma-en-resultados.png](histograma-en-resultados.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

La primera validación del ejecutor esperaba columnas distintas. La relectura de la respuesta ya registrada comprobó la tabla personalizada del manifiesto y completó las verificaciones de esta ficha sin otro turno.
