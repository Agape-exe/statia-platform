# 5.1 Espera inicial y descripción sin análisis

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Guiones 1 y 2. Abrir conversación sin pedido. Luego pedir que describa el archivo sin calcular.

## Salida esperada

Antes del primer mensaje solo hay bienvenida local; al describir no crea registros de análisis ni tablas de cálculo.

## Resultado y estado final

**OBSERVADO** · Terra respondió automáticamente al adjuntar antes de una solicitud escrita. La descripción automática y la solicitada dejaron cero análisis guardados.

[consola.txt](consola.txt) · [bienvenida-sin-analisis.png](bienvenida-sin-analisis.png) · [descripcion-sin-calculo.png](descripcion-sin-calculo.png) · [observacion.png](observacion.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
