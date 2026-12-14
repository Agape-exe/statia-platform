# 1.15 Núcleo de configuración y autenticación

## Objetivo y trazabilidad

Tipo unitaria · área Acceso · severidad 1.

Acceso. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/1.15).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ejecutar las unidades de configuración y del ciclo de la dependencia de Auth; el proveedor de sesión se sustituye por un doble.

## Procedimiento y comando

pytest con la selección `tests/test_app.py::test_rejects_non_exact_origins pruebas/soporte/caja_blanca.py::test_auth_dependency_releases_store`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/1.15/ejecutar.py
```

## Resultado esperado

Validaciones y cierre del cliente pasan y queda el recuento de pytest.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 10 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
