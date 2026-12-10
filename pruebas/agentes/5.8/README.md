# 5.8 Análisis de tesis sin instrumento

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Crear una conversación de tesis, elegir No tengo instrumento y adjuntar coma_decimal.csv. Solicitar descriptivos verificados de peso para los identificadores 0, 1 y 2.

## Salida esperada

La conversación registra cero instrumentos. Terra entrega el descriptivo con tres casos y media 61,5 en una tabla respaldada por el manifiesto.

## Resultado y estado final

**PASE** · La tesis registró un dataset y cero instrumentos. El manifiesto y la tabla recuperados confirmaron n=3 y media 61,5. La relectura consumió cero turnos nuevos.

[consola.txt](consola.txt) · [observacion.png](observacion.png) · [seguimiento.txt](seguimiento.txt) · [tesis-sin-instrumento.png](tesis-sin-instrumento.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

La primera validación del ejecutor esperaba columnas distintas. La relectura de la respuesta ya registrada comprobó la tabla personalizada del manifiesto y completó las verificaciones de esta ficha sin otro turno.
