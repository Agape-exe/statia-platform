# 4.26 Ramas de generación de notebooks

## Objetivo y trazabilidad

Tipo caja-blanca · área Datos y resultados · severidad 2.

Datos y resultados. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir services/notebooks.py, api/notebooks.py y notebook_runtime.py con tests/test_notebooks.py.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/4.26/ejecutar.py
```

## Resultado esperado

Se informan líneas y ramas por archivo y se declaran las pendientes. El runtime que corre dentro del notebook ejecutado queda fuera de esta medición.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
