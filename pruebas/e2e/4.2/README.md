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

**OBSERVADO** · Chat y Resultados devolvieron media 25.0 con n=4.0, histograma PNG y ZIP de 19600 bytes. Revisión de criterios: Se comprobó el marcador y la entrega del PNG por API. Faltó observar el histograma en la interfaz.

- ✔ La respuesta incluye una tabla respaldada
- ✔ La media es la esperada (25 con 4 observaciones)
- — Se muestra el histograma
- ✔ Resultados recupera el registro de la conversación
- ✔ El ZIP contiene CSV, PNG y resumen

Comprobaciones adicionales

- ✔ La respuesta incluye una tabla respaldada por el análisis
- ✔ La media esperada es 25 con cuatro observaciones y dos excluidas
- ✔ El chat referencia un histograma servido como PNG
- ✔ El ZIP contiene CSV con datos, PNG y resumen concordante

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/e2e/4.2/resultado.json).
