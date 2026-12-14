# 1.8 Disponibilidad de Supabase Auth

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.8).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Auth del despliegue: ajustes públicos con la clave publicable y el inicio de sesión hecho a mano.

## Procedimiento y comando

Iniciar sesión a mano y observar la respuesta de Auth y del listado propio.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.8/ejecutar.py
```

## Resultado esperado

Auth devuelve HTTP 200 y declara habilitado el acceso por correo.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Ajustes públicos de Auth: HTTP 200, acceso por correo habilitado True. Listado propio con sesión manual: HTTP 200.

- ✔ Auth devuelve HTTP 200
- ✔ Auth declara habilitado el acceso por correo

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/1.8/resultado.json).
