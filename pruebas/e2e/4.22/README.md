# 4.22 Del CSV al notebook ejecutado fuera de Statia

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** La evidencia del caso productor de la misma campaña.

## Escenario y entradas

Subir descriptivo.csv (id y puntaje 10, 20, 30, 40, 60, 80), pedir media y tamaño muestral de los cuatro primeros IDs con tabla e histograma, abrir Resultados y Notebooks y ejecutar el notebook en un entorno aislado.

## Procedimiento y comando

Recorrido completo con el guion de 4.2 y ejecución del notebook en un entorno aislado.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.22/ejecutar.py
```

## Resultado esperado

n=4 y media 25 con tolerancia 1e-8, histograma PNG válido y ZIP recalculado fuera del servidor.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El notebook se ejecutó en un contenedor python:3.12-slim desechable: media [25.0], n [4.0], PNG válido True.

- ✔ El notebook termina fuera de Statia sin credenciales
- ✔ n = 4 y media 25 (tolerancia 1e-8)
- ✔ Genera un histograma PNG válido y un ZIP recalculado

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/e2e/4.22/resultado.json).
