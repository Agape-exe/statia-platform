# 3.7 Servicios de instrumentos

## Objetivo y trazabilidad

Tipo unitaria · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/3.7).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar unidades de extracción y consulta de texto para DOCX y PDF con materiales sintéticos de la suite.

## Procedimiento y comando

pytest con la selección `tests/test_instruments.py::test_layout_equivalent_codes_retrieve_real_text tests/test_instruments.py::test_retrieval_distinguishes_no_text_and_no_match_and_keeps_codes_exact tests/test_instruments.py::test_docx_tables_headers_unicode_sections_and_original_unchanged`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/3.7/ejecutar.py
```

## Resultado esperado

Las unidades pasan y queda el recuento por selección.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 10 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
