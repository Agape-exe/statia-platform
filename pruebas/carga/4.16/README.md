# 4.16 Registros concurrentes con sesión y sin IA

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.16).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para cada escalón.

## Escenario y entradas

Ocho GET de registros con cuatro conexiones autorizadas en FastAPI local sobre un dataset conocido. Medir estado, filas, mediana y percentil 95.

## Procedimiento y comando

Escalones de 10, 25, 30 y 50 usuarios virtuales con permiso previo para cada uno.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.16/ejecutar.py
```

## Resultado esperado

Las ocho solicitudes devuelven los registros correctos y 200 y dejan sus latencias y memoria muestreada.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**FALLA** · 10: 291 lecturas, p50 344.0 ms, p95 máx. 1093.0 ms, error 0.00%; 25: 717 lecturas, p50 375.0 ms, p95 máx. 1453.0 ms, error 0.00%; 30: 857 lecturas, p50 344.0 ms, p95 máx. 1469.0 ms, error 0.00%; 50: 1405 lecturas, p50 313.0 ms, p95 máx. 2656.0 ms, error 0.00% (no cumple: p95 por tipo ≤ 2500 ms). Turnos de OpenAI enviados: 6. Memoria y reinicios del servidor no observables.

- ✔ El escalón de 10 cumple los umbrales
- ✔ El escalón de 25 cumple los umbrales
- ✔ El escalón de 30 cumple los umbrales
- ✘ El escalón de 50 cumple los umbrales

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [muestras.csv](muestras.csv)
