# 4.2 Chat, análisis y descarga de resultados

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/4.2).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Pedir en la web publicada descriptivos y un histograma sobre una columna con media conocida, abrir Resultados y descargar el ZIP.

## Procedimiento y comando

Guion canónico de descriptivos e histograma; Resultados y ZIP.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.2/ejecutar.py
```

## Resultado esperado

La respuesta incluye tabla respaldada, media esperada e histograma. Resultados recupera el registro de la conversación y el ZIP contiene CSV, PNG y resumen.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Un turno devolvió media 25 con 4 observaciones, tabla e histograma cargado; Resultados lo listó con su conversación y el ZIP (19.655 bytes) trajo resumen.md, dos CSV y un PNG válido. Observación: la línea de filtros de Resultados y de resumen.md incluye una tupla en crudo, ('id', 'in', ['1', '2', '3', '4']), junto al texto legible. El CSV se colocó en el selector del clip por script, el turno automático se bloqueó y el ZIP se leyó en memoria.

- ✔ La respuesta incluye una tabla respaldada
- ✔ La media es la esperada (25 con 4 observaciones)
- ✔ Se muestra el histograma
- ✔ Resultados recupera el registro de la conversación
- ✔ El ZIP contiene CSV, PNG y resumen

[resultado.json](resultado.json) · [consola.txt](consola.txt)
