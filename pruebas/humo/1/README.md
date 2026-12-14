# 1 Arranque y protección mínima

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

https://api.statia.me y https://app.statia.me sin sesión: salud, ruta privada y pantalla de acceso.

## Procedimiento y comando

GET /health y GET anónimo de una ruta privada; en el navegador sin sesión, abrir /dashboard.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1/ejecutar.py
```

## Resultado esperado

HTTP 200 con status ok, la pantalla de acceso carga, una ruta privada devuelve 401 y el navegador redirige a /login.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Salud HTTP 200; ruta privada anónima HTTP 401. El navegador integrado redirigió /dashboard a /login.

- ✔ GET /health devuelve 200 con status ok
- ✔ La pantalla de acceso carga
- ✔ Una ruta privada sin credencial devuelve 401
- ✔ El navegador redirige /dashboard a /login

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/1/resultado.json).
