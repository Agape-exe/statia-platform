# 2.20 Proyecto de tesis con contexto y análisis

## Objetivo y trazabilidad

Tipo e2e · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/2.20).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Crear tesis, guardar un título metodológico, adjuntar encuesta SPSS sintética y pedir descriptivos de edad con el título como referencia.

## Procedimiento y comando

Tesis con título guardado, SAV sintético y un turno de descriptivos.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/2.20/ejecutar.py
```

## Resultado esperado

Contexto conserva el título y el análisis de edad queda enlazado a la conversación con el número válido de observaciones.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**FALLA** · FALLA parcial: el título se conservó y se usó, y la tabla dio n=58, 2 ausentes, media 45,31, igual que el cálculo independiente; pero el manifiesto guardó n_usado=60 y n_excluido=0, y la tarjeta y la cabecera de Resultados muestran «60 usados y 0 excluidos», contradiciendo su propia tabla.

- ✔ Contexto conserva el título guardado y el chat lo usa como referencia
- ✔ El análisis de edad queda enlazado a la conversación
- ✔ La tabla declara las 58 observaciones válidas y los 2 perdidos
- ✘ El registro guardado del análisis lleva el número válido de observaciones

[resultado.json](resultado.json) · [consola.txt](consola.txt)
