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

**PASE** · Los ajustes públicos de Auth respondieron 200 con el acceso por correo habilitado; el inicio a mano obtuvo 200 en Auth y en el listado propio.

- ✔ Auth devuelve HTTP 200
- ✔ Auth declara habilitado el acceso por correo

[resultado.json](resultado.json) · [consola.txt](consola.txt)
