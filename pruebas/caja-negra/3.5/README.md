# 3.5 Límite de tamaño de carga

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.5).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Corriente multipart a través del lector real con max_file_bytes configurado; probar límite exacto y un byte por encima.

## Procedimiento y comando

pytest con la selección `pruebas/soporte/caja_negra.py::test_limite_de_tamano`, sin credenciales ni proveedores.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.5/ejecutar.py
```

## Resultado esperado

El límite se admite y el exceso se rechaza con 413 y mensaje legible; no se persiste.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · pytest: 1 aprobadas, 0 fallidas, 0 errores, 0 omitidas.

- ✔ La selección termina sin fallos ni errores
- ✔ Hay al menos una prueba aprobada y ninguna omitida

[resultado.json](resultado.json) · [consola.txt](consola.txt)
