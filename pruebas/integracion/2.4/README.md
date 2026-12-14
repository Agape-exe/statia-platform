# 2.4 Aislamiento RLS entre dos cuentas

## Objetivo y trazabilidad

Tipo integracion · área Proyectos y contexto · severidad 1.

Proyectos y contexto. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/2.4).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Dos sesiones reales y exclusivamente un proyecto de prueba conocido. Consultar desde la cuenta ajena y comprobar persistencia con la propietaria.

## Procedimiento y comando

Con dos sesiones, consultar un proyecto sintético de la propietaria desde la otra cuenta.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/2.4/ejecutar.py
```

## Resultado esperado

La cuenta ajena no ve el proyecto en REST ni sus archivos en FastAPI y la propietaria conserva el acceso.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
