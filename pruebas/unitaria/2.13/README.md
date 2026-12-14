# 2.13 Servicio frontend de cambios a CSV

## Objetivo y trazabilidad

Tipo unitaria · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/2.13).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar la unidad que importa changesCsv real desde services/correction, con entradas sintéticas.

## Procedimiento y comando

Vitest (`src/test/correction.test.tsx -t la lista de cambios en CSV`) en jsdom con dobles de los servicios.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/2.13/ejecutar.py
```

## Resultado esperado

El CSV escapa comillas y evita que queden fórmulas activas; Vitest informa el recuento.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Vitest: Test Files  1 passed (1) · Tests  1 passed | 4 skipped (5)

- ✔ Vitest termina sin fallos
- ✔ Hay al menos una prueba aprobada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
