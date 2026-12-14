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

**PASE** · Tabla con n=58.0, perdidos=2.0 y media=44.46551724137931. Resultados guardó 58 usados y 2 excluidos.

- ✔ Contexto conserva el título guardado y el chat lo usa como referencia
- ✔ El análisis de edad queda enlazado a la conversación
- ✔ La tabla declara las 58 observaciones válidas y los 2 perdidos
- ✔ El registro guardado del análisis lleva el número válido de observaciones

Comprobaciones adicionales

- ✔ Contexto conserva el título y el chat lo usa
- ✔ La tabla declara 58 válidos y 2 perdidos
- ✔ La media coincide con la lectura independiente a la precisión mostrada
- ✔ El listado y el manifiesto persistido guardan 58 usados y 2 excluidos

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/e2e/2.20/resultado.json).
