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

**PASE** · La cuenta ajena no vio el proyecto ni sus rutas y la propietaria conservó el acceso.

- ✔ propietaria: ve 1 filas del proyecto
- ✔ propietaria: files responde 200
- ✔ propietaria: research-context responde 200
- ✔ propietaria: conversations responde 200
- ✔ cuenta ajena: ve 0 filas del proyecto
- ✔ cuenta ajena: files responde 404
- ✔ cuenta ajena: research-context responde 404
- ✔ cuenta ajena: conversations responde 404

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/2.4/resultado.json).
