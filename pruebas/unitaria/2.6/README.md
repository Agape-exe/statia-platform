# 2.6 Contratos de modelos del backend

## Objetivo y trazabilidad

Tipo unitaria · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/2.6).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar validación del esquema confirmado de tesis y rechazo de versiones con tipo incorrecto.

## Procedimiento y comando

pytest con la selección `tests/test_research_context.py::test_unknown_information_and_discipline_specific_fields pruebas/soporte/caja_blanca.py::test_context_version_is_strict`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/2.6/ejecutar.py
```

## Resultado esperado

Los controles de Pydantic pasan y queda el recuento de pytest.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 2 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
