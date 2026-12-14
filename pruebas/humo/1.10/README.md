# 1.10 Primer listado del panel tras autenticarse

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.10).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Entrar desde Edge local con la cuenta autorizada y observar el GET de proyectos del panel al iniciar sesión.

## Procedimiento y comando

Observar el GET de proyectos del panel en el mismo inicio de sesión que 1.3.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.10/ejecutar.py
```

## Resultado esperado

Auth y el listado devuelven HTTP 200, el panel carga y muestra el control de sesión.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
