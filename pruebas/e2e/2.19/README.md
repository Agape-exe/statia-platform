# 2.19 Proyecto general con recuento verificable

## Objetivo y trazabilidad

Tipo e2e · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/2.19).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Crear un proyecto general desde el panel. Adjuntar la encuesta TSV sintética de Formatos, solicitar frecuencias del campo categórico y recuperar el análisis desde Resultados.

## Procedimiento y comando

Proyecto general, TSV sintético y un turno de frecuencias; recuperar desde Resultados.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/2.19/ejecutar.py
```

## Resultado esperado

Se presenta el modo general y las frecuencias guardadas coinciden con el recuento independiente del archivo.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
