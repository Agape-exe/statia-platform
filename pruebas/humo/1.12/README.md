# 1.12 Disponibilidad pública de API y aplicación

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.12).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Ejecutar solo dos GET sin credenciales ni redirecciones, uno a https://api.statia.me/health y otro a https://app.statia.me.

## Procedimiento y comando

Un GET a https://api.statia.me/health y otro a https://app.statia.me, sin credenciales ni redirecciones.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.12/ejecutar.py
```

## Resultado esperado

Salud HTTP 200 con status ok y aplicación HTTP 200 con contenido HTML.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · GET https://api.statia.me/health → 200 application/json · GET https://app.statia.me → 200 text/html; charset=utf-8

- ✔ https://api.statia.me/health responde lo esperado
- ✔ https://app.statia.me responde lo esperado

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/1.12/resultado.json).
