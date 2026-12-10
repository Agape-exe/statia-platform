# 5.6 Trazabilidad cruzada de la salida histórica de OpenAI

- **Tipo** · integracion
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Releer el registro del turno de 4.2 y las dos consolas reales de ese caso. Conciliar la proyección del manifiesto, los marcadores y las entradas del ZIP sin llamar al proveedor.

## Salida esperada

El análisis de tabla y gráfico y el contraste de solo tabla concuerdan con la evidencia persistida. Se identifica el alcance de la evidencia conservada.

## Resultado y estado final

**PASE** · La evidencia real de 4.2 concilió media, n, marcadores y contenido del ZIP en las dos variantes. Cero turnos nuevos.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Evidencia reutilizada

[Salida de tabla y gráfico de 4.2](../../e2e/4.2/consola.txt) · [Salida de solo tabla](../../e2e/4.2/consola-tabla.txt). Las consolas conservan la proyección del manifiesto, la traza y los nombres del ZIP.
