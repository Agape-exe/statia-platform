# 4.18 Memoria al recorrer todas las hojas

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.18).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ingesta de un XLS sintético de dos hojas y lectura alternada de sus tablas en tres rondas.

## Procedimiento y comando

Procesos locales de ingesta y lectura con archivos sintéticos generados en una carpeta temporal.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.18/ejecutar.py
```

## Resultado esperado

La cuenta de columnas y filas es estable por hoja en tres rondas. Se registran latencias y máximos RSS.

## Riesgo y limpieza

Riesgo de ejecución medio. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · sintetico.xls: 380928 bytes, ingesta en 1.53 s. Tres rondas sobre dos hojas de 3 columnas y 3000 filas, conteos estables y RSS combinado máximo 123.9 MiB.

- ✔ sintetico.xls genera tablas derivadas
- ✔ sintetico.xls conserva sus bytes
- ✔ Hay al menos dos tablas
- ✔ Columnas y filas estables en tres rondas

[resultado.json](resultado.json) · [consola.txt](consola.txt)
