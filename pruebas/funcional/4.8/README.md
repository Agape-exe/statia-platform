# 4.8 Error de listado y recuperación al reintentar

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 2.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.8).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Datos en jsdom con el listado de archivos fallando la primera vez.

## Procedimiento y comando

Vitest (`src/test/datos-reintento.test.tsx`) en jsdom con dobles de los servicios.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.8/ejecutar.py
```

## Resultado esperado

Se muestra el error y Reintentar recupera el estado vacío con una segunda consulta.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Vitest: Test Files  1 passed (1) · Tests  1 passed (1)

- ✔ Vitest termina sin fallos
- ✔ Hay al menos una prueba aprobada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
