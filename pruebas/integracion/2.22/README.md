# 2.22 Reaplicación ordenada de migraciones en base nueva

## Objetivo y trazabilidad

Tipo integracion · área Proyectos y contexto · severidad 1.

Proyectos y contexto. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/2.22).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

PostgreSQL local en PGlite con Auth y Storage emulados. Aplicar las trece migraciones en orden y reaplicar la última. Medir catálogo, formato y privacidad del bucket.

## Procedimiento y comando

PGlite con las migraciones del repositorio (soporte/sql.mjs, modo `migraciones`).

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/2.22/ejecutar.py
```

## Resultado esperado

Aplican las trece en orden. Reaplicar 013 conserva catálogo, bucket privado y tipos de formatos habilitados.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Reaplicación 013: catálogo y MIME idénticos; bucket privado.

- ✔ Las aserciones SQL pasan

[resultado.json](resultado.json) · [consola.txt](consola.txt)
