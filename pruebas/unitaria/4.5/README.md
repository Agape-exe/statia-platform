# 4.5 Contrato de exportación de resultados

## Objetivo y trazabilidad

Tipo unitaria · área Datos y resultados · severidad 1.

Datos y resultados. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/4.5).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar el caso existente de resultados, filtrado y ZIP con proveedores de prueba.

## Procedimiento y comando

pytest con la selección `tests/test_chat_terra.py::test_results_module_lists_filters_and_exports_without_code`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/4.5/ejecutar.py
```

## Resultado esperado

Los artefactos y el resumen se recuperan y el código de análisis queda fuera de la API.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 1 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
