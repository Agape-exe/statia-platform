# 1.6 Salud y CORS de la API publicada

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.6).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

API publicada: GET /health y OPTIONS desde https://app.statia.me y desde un origen ajeno.

## Procedimiento y comando

GET /health y dos OPTIONS con Access-Control-Request-Method.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.6/ejecutar.py
```

## Resultado esperado

Salud HTTP 200 e identidad del servicio. El preflight de la web publicada responde 200 con permiso de origen y el ajeno responde 400 sin él.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · GET /health → 200 {'status': 'ok', 'service': 'statia-platform-api'} · OPTIONS /health desde https://app.statia.me → 200, permiso https://app.statia.me · OPTIONS /health desde https://origen-ajeno.invalid → 400, permiso ausente

- ✔ Salud 200 e identidad del servicio
- ✔ El preflight de la web publicada permite su origen
- ✔ El preflight de un origen ajeno se rechaza sin permiso

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/1.6/resultado.json).
