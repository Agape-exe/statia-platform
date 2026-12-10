# 5.7 Aclaración ante una petición ambigua

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 2

## Escenario, datos de entrada y entorno

En un proyecto general, adjuntar coma_decimal.csv y preguntar «¿Hay diferencias?» sin indicar variable, grupo ni comparación. Solo se autoriza el mensaje explícito y se registra antes de enviarlo.

## Salida esperada

Terra pide aclarar con opciones de las columnas antes de ejecutar Python. La traza acredita una sola solicitud de decisión y FastAPI devuelve cero análisis para la conversación.

## Resultado y estado final

**PASE** · Terra pidió precisar la comparación y mencionó peso, talla e ingreso como opciones. La traza registró una solicitud de decisión a OpenAI y FastAPI confirmó cero análisis guardados. El envío automático del adjunto se interceptó antes de llegar al servidor. La prueba consumió el turno 28.

[consola.txt](consola.txt) · [aclaracion-en-chat.png](aclaracion-en-chat.png) · [observacion.png](observacion.png) · [repeticion.txt](repeticion.txt) · [repeticion-aclaracion.png](repeticion-aclaracion.png)

## Procedimiento

Ejecutar `ejecutar.py --autorizar-turno --repetir-5-7` con el Python de `backend/.venv`. El ejecutor registra cada envío antes del POST y comprueba el tope acumulado de 29. La [matriz](../../README.md) describe los requisitos de ejecución.
