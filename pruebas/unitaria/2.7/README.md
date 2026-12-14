# 2.7 Componentes React de conversación y resultados

## Objetivo y trazabilidad

Tipo unitaria · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/2.7).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar las unidades de componentes de resultados y selección de hoja, con jsdom y servicios sustituidos por dobles.

## Procedimiento y comando

Vitest (`src/test/chat-results.test.tsx src/test/excel-multihoja.test.tsx`) en jsdom con dobles de los servicios.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/2.7/ejecutar.py
```

## Resultado esperado

Las pruebas de estados, interacción y navegación de hojas pasan en Vitest.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
