# 2.14 Biblioteca frontend de transporte y procedencia

## Objetivo y trazabilidad

Tipo unitaria · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/2.14).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar el cliente autenticado de la API y la utilidad de procedencia en Vitest, con transporte doble.

## Procedimiento y comando

Vitest (`src/test/api.test.ts src/test/providers.test.tsx`) en jsdom con dobles de los servicios.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/2.14/ejecutar.py
```

## Resultado esperado

Las unidades pasan y queda el recuento por selección.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Vitest: Test Files  2 passed (2) · Tests  12 passed (12)

- ✔ Vitest termina sin fallos
- ✔ Hay al menos una prueba aprobada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
