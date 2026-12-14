# 4.16 Carga escalonada de sesiones simultáneas

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.16).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para cada escalón.

## Escenario y entradas

Sesiones virtuales sobre la API publicada con la cuenta principal, en escalones de 10, 25, 30 y 50: lecturas continuas, ingestas y turnos de IA.

## Procedimiento y comando

Escalones de 10, 25, 30 y 50 usuarios virtuales con permiso previo para cada uno.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.16/ejecutar.py
```

## Resultado esperado

Cada escalón: error ≤ 1 %, p50 de lectura ≤ 800 ms, p95 por tipo de lectura ≤ 2500 ms, ingesta ≤ 45 s y turno ≤ 120 s. El escalón de 30 decide la aceptación y el de 50 mide el margen.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · 10: 295 lecturas, p50 312.0 ms, p95 máx. 719.0 ms, error 0.00%; 25: 731 lecturas, p50 282.0 ms, p95 máx. 610.0 ms, error 0.00%; 30: 870 lecturas, p50 297.0 ms, p95 máx. 594.0 ms, error 0.00%; 50: 1446 lecturas, p50 296.0 ms, p95 máx. 547.0 ms, error 0.00%. Turnos de OpenAI enviados: 6. Memoria y reinicios del servidor no observables.

- ✔ El escalón de 10 cumple los umbrales
- ✔ El escalón de 25 cumple los umbrales
- ✔ El escalón de 30 cumple los umbrales
- ✔ El escalón de 50 cumple los umbrales

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [muestras.csv](muestras.csv)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/carga/4.16/resultado.json).
