# 2.12 Páginas de acceso, panel y espacio de trabajo

## Objetivo y trazabilidad

Tipo unitaria · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/2.12).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Seleccionar los grupos de formularios, proyectos y espacio de trabajo de flows.test.tsx, con jsdom y dobles de persistencia.

## Procedimiento y comando

Vitest (`src/test/flows.test.tsx -t formularios de autenticación|^proyectos |espacio de trabajo`) en jsdom con dobles de los servicios.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/2.12/ejecutar.py
```

## Resultado esperado

Pasan las unidades de las tres páginas y se informa el recuento de Vitest.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Vitest: Test Files  1 passed (1) · Tests  9 passed | 5 skipped (14)

- ✔ Vitest termina sin fallos
- ✔ Hay al menos una prueba aprobada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
