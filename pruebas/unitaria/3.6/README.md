# 3.6 Servicios de perfilado y tipos de datos

## Objetivo y trazabilidad

Tipo unitaria · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/3.6).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar la selección de perfilado sobre JSON disperso, marcadores, categorías y conversiones locales de números.

## Procedimiento y comando

pytest con la selección `tests/test_profiling.py::test_json_sparse_tabular_and_sample tests/test_profiling.py::test_numeric_missing_markers_preserve_source_and_infer_number tests/test_profiling.py::test_legitimate_category_na_mixed_empty_ids_and_year pruebas/soporte/caja_blanca.py::test_profile_numeric_conversion`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/3.6/ejecutar.py
```

## Resultado esperado

Pasan las aserciones sobre columnas, ausentes, identificadores y conversiones, con recuento real.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 13 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
