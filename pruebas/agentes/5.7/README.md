# 5.7 Aclaración ante una petición ambigua

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 2

## Escenario, datos de entrada y entorno

En un proyecto general, adjuntar el CSV pequeño coma_decimal.csv y preguntar «¿Hay diferencias?» sin indicar variable, grupo ni comparación.

## Salida esperada

Terra pide aclarar qué comparar y no guarda un análisis ni muestra cifras de una comparación sin definir.

## Resultado y estado final

**OBSERVADO** · Terra pidió precisar la comparación, pero guardó antes un descriptivo de peso y talla para los 10 casos. FastAPI devolvió el manifiesto con una tabla y cero gráficos.

[consola.txt](consola.txt) · [aclaracion-en-chat.png](aclaracion-en-chat.png) · [observacion.png](observacion.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

El envío requiere `--autorizar-turno` y se registra en el contador antes del POST. Los envíos automáticos y los reintentos se interceptan.
