# 1.2 Límites de contraseña en registro

## Objetivo y trazabilidad

Tipo caja-negra · área Acceso · severidad 2.

Acceso. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/1.2).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Formulario de registro en jsdom con el alta sustituida por un doble: mínimo menos uno, mínimo exacto y confirmación distinta.

## Procedimiento y comando

Vitest (`src/test/registro-limites.test.tsx`) en jsdom con dobles de los servicios.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/1.2/ejecutar.py
```

## Resultado esperado

El formulario rechaza la longitud inferior y la confirmación distinta. La longitud exacta produce una sola llamada de alta al doble.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Vitest: Test Files  1 passed (1) · Tests  3 passed (3)

- ✔ Vitest termina sin fallos
- ✔ Hay al menos una prueba aprobada

[resultado.json](resultado.json) · [consola.txt](consola.txt)
