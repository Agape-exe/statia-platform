# 5.1 Espera inicial y descripción sin análisis

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Guiones 1 y 2. Abrir una conversación, adjuntar los datos y luego pedir que describa el archivo sin calcular.

## Salida esperada

Antes de adjuntar o escribir, se muestra la bienvenida local. Al adjuntar datos, Terra los describe y pregunta qué análisis se desea, sin ejecutar cálculos ni guardar análisis. La descripción pedida expresamente tampoco genera resultados.

## Resultado y estado final

**PASE** · Terra describió los datos al adjuntarlos. La descripción automática y la solicitada dejaron cero análisis guardados. Criterio corregido: la descripción al adjuntar es el comportamiento diseñado; no se guarda ningún análisis.

[consola.txt](consola.txt) · [bienvenida-sin-analisis.png](bienvenida-sin-analisis.png) · [descripcion-sin-calculo.png](descripcion-sin-calculo.png) · [observacion.png](observacion.png)

## Observación operativa

Cada adjunto consume un turno de OpenAI. La consola conserva la aserción del criterio anterior. Se revisó el resultado existente sin repetir el caso.

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
