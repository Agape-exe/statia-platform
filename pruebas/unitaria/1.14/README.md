# 1.14 API de FastAPI en ASGI

## Objetivo y trazabilidad

Tipo unitaria · área Acceso · severidad 1.

Acceso. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/1.14).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar una selección de rutas de salud y respuestas de despliegue con TestClient, en proceso aislado y sin servicios remotos.

## Procedimiento y comando

pytest con la selección `tests/test_app.py::test_health tests/test_app.py::test_missing_route tests/test_app.py::test_authorized_cors_preflight_and_diagnostic_headers`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/1.14/ejecutar.py
```

## Resultado esperado

Pasan las aserciones seleccionadas y queda el recuento de pytest.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 3 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
