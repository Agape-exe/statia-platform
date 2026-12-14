# 3.1 Cobertura de ramas de lectura y contexto

## Objetivo y trazabilidad

Tipo caja-blanca · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/3.1).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Coverage.py sobre perfilado, texto, formatos, instrumentos y contexto. Suites de perfilado, formatos, instrumentos y contexto.

## Procedimiento y comando

Coverage.py con ramas sobre las suites de lectura y contexto y el proceso de ingesta.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/3.1/ejecutar.py
```

## Resultado esperado

Todas las pruebas seleccionadas pasan y Coverage emite cobertura por archivo con ramas y líneas pendientes.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
