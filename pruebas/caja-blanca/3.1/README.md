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

**PASE** · services/profiling.py: líneas 311/362, ramas 106/130 (81.5%). services/text_tables.py: líneas 236/296, ramas 94/132 (71.2%). services/formats.py: líneas 19/19, ramas 2/2 (100.0%). services/instruments.py: líneas 205/217, ramas 93/106 (87.7%). services/research_context.py: líneas 17/18, ramas 5/6 (83.3%). models/research_context.py: líneas 42/42, ramas 6/6 (100.0%). api/research_context.py: líneas 27/28, ramas 5/6 (83.3%). Medición directa del proceso de ingesta: 64%.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas
- ✔ La medición directa del proceso de ingesta termina con salida 0

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
