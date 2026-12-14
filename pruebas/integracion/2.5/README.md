# 2.5 Migraciones y políticas en PostgreSQL local

## Objetivo y trazabilidad

Tipo integracion · área Proyectos y contexto · severidad 1.

Proyectos y contexto. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/2.5).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Runner Node y PGlite con migraciones SQL de Supabase, usuarios sintéticos y políticas de proyectos, contexto, chat y Storage.

## Procedimiento y comando

`npm test` en supabase/ con PGlite.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/2.5/ejecutar.py
```

## Resultado esperado

Las comprobaciones SQL pasan; documentan el esquema local.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · PGlite: 12 de 12 aprobadas, 0 fallos.

- ✔ Las comprobaciones SQL terminan sin fallos

[resultado.json](resultado.json) · [consola.txt](consola.txt)
