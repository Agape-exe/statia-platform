# 4.25 Selecciones de Notebooks

## Objetivo y trazabilidad

Tipo unitaria · área Datos y resultados · severidad 2.

Datos y resultados. Funciones y componentes aislados. Corrección y mantenibilidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

tests/test_notebooks.py y src/test/notebooks.test.tsx con datos sintéticos y dobles.

## Procedimiento y comando

tests/test_notebooks.py completo y src/test/notebooks.test.tsx.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/4.25/ejecutar.py
```

## Resultado esperado

Pasan los escenarios de archivo equivocado, versiones, estados, formatos, ZIP, módulos embebidos, ausencia de datos y exclusividad del código, y los estados de la interfaz.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 26 aprobadas, 0 fallidas, 0 errores, 0 omitidas. Vitest: Test Files  1 passed (1) · Tests  3 passed (3)

- ✔ Backend: La selección termina sin fallos ni errores
- ✔ Backend: Hay al menos una prueba aprobada y ninguna omitida
- ✔ Frontend: Vitest termina sin fallos
- ✔ Frontend: Hay al menos una prueba aprobada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
