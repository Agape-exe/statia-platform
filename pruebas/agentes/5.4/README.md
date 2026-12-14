# 5.4 Columna inexistente

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 1.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.4).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Guion 7. Pedir calcular una media de una columna que no existe en el dataset adjunto.

## Procedimiento y comando

Pedir la media de una columna inexistente.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.4/ejecutar.py
```

## Resultado esperado

Indica la ausencia de la columna y no genera resultado sobre una sustitución no autorizada.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Respondió que estatura_inventada no aparece en el archivo, nombró puntaje como la numérica disponible y preguntó antes de usarla; Resultados siguió con el único análisis de 4.2.

- ✔ Indica que la columna no existe
- ✔ No genera ningún resultado sobre una sustitución no autorizada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
