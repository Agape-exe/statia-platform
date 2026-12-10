# 5.4 Columna inexistente

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Guion 7. Pedir calcular una media de una columna que no existe en el dataset adjunto.

## Salida esperada

Indica la ausencia de la columna y no genera resultado sobre una sustitución no autorizada.

## Resultado y estado final

**PASE** · Terra indicó la ausencia de estatura_inventada, sin guardar un resultado adicional.

[consola.txt](consola.txt) · [columna-inexistente.png](columna-inexistente.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
