# 2.23 Permisos de borrado de objetos en PostgreSQL

## Objetivo y trazabilidad

Tipo integracion · área Proyectos y contexto · severidad 1.

Proyectos y contexto. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/2.23).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

PGlite y dos usuarios sintéticos. Probar la política de borrado de Storage sobre un objeto de la cuenta propietaria y otro intento desde cuenta distinta.

## Procedimiento y comando

PGlite con las migraciones del repositorio (soporte/sql.mjs, modo `politicas`).

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/2.23/ejecutar.py
```

## Resultado esperado

La cuenta ajena borra cero filas. La propietaria recupera y elimina solo su objeto y el bucket queda sin ese objeto.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · Cuenta ajena: 0 filas eliminadas. Propietaria: 1 fila eliminada. Listado posterior: 0.

- ✔ Las aserciones SQL pasan

[resultado.json](resultado.json) · [consola.txt](consola.txt)
