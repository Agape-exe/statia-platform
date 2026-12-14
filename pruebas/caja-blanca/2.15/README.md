# 2.15 Ramas de contexto de investigación

## Objetivo y trazabilidad

Tipo caja-blanca · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/2.15).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir API, modelo y servicio de contexto. Recorrer las salidas para proyectos generales, sin contexto, con revisión válida y con revisión rechazada.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/2.15/ejecutar.py
```

## Resultado esperado

Se informan líneas y ramas por archivo, con las pruebas adicionales ejecutadas.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
