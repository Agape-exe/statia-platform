# 4.14 Volver a un libro multihoja después de recargar

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/4.14).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Adjuntar el XLS sintético de dos hojas, abrir la segunda hoja desde Datos, recargar el módulo y volver a abrir esa hoja y descargar el libro.

## Procedimiento y comando

Adjuntar un XLS de dos hojas, abrir la segunda, recargar y descargar.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.14/ejecutar.py
```

## Resultado esperado

Se puede consultar la segunda hoja antes y después de recargar y se conserva la descarga original exacta.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Datos mostró Hoja2 (puntaje 21, 22, 23) antes y después de recargar. La API devolvió páginas distintas por hoja y la descarga coincidió byte a byte.

- ✔ La segunda hoja se puede consultar antes de recargar
- ✔ La segunda hoja se puede consultar después de recargar
- ✔ La descarga conserva el original exacto

Comprobaciones adicionales

- ✔ Cada hoja devuelve sus propias tres filas y la segunda conserva la misma página al volver a solicitarla
- ✔ La descarga conserva exactamente el original

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/hoja2_antes.jpg](evidencia/hoja2_antes.jpg) · [evidencia/hoja2_despues_de_recargar.jpg](evidencia/hoja2_despues_de_recargar.jpg)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/e2e/4.14/resultado.json).
