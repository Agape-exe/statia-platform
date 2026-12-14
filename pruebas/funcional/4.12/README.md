# 4.12 Filtrar y recuperar un análisis tras recargar

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 1.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.12).

## Entorno y precondiciones

**despliegue.** La evidencia del caso productor de la misma campaña.

## Escenario y entradas

En un proyecto general con CSV de Formatos, pedir un análisis de un subconjunto conocido. Verificar el manifiesto, recargar Resultados y volver a seleccionar el filtro por conversación.

## Procedimiento y comando

Usa el análisis real de 4.2: recargar Resultados y filtrar por conversación.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.12/ejecutar.py
```

## Resultado esperado

El tamaño muestral coincide con el subconjunto y el resultado reaparece en Resultados y enlaza a su conversación.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Tras recargar Resultados y filtrar por la conversación, reapareció el análisis con 4 casos usados y 2 excluidos y su enlace abrió la conversación de origen con la respuesta de media 25. Sin turno nuevo.

- ✔ El tamaño muestral coincide con el subconjunto (4 de 6)
- ✔ El resultado reaparece en Resultados tras recargar y con el filtro por conversación
- ✔ El resultado enlaza a su conversación

[resultado.json](resultado.json) · [consola.txt](consola.txt)
