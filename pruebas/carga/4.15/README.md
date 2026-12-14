# 4.15 Derivación en tres tamaños de archivo de prueba

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.15).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ingesta en subproceso de un CSV, un TSV y un XLS sintéticos de tamaños distintos.

## Procedimiento y comando

Procesos locales de ingesta y lectura con archivos sintéticos generados en una carpeta temporal.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.15/ejecutar.py
```

## Resultado esperado

Cada entrada se perfila y deriva. Se registran tiempo, bytes y memoria sin umbral de SLA.

## Riesgo y limpieza

Riesgo de ejecución medio. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
