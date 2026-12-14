# 1.3 Inicio de sesión confirmado

## Objetivo y trazabilidad

Tipo funcional · área Acceso · severidad 1.

Acceso. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/1.3).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Navegador, Supabase real y primera cuenta autorizada.

## Procedimiento y comando

La propietaria inicia sesión a mano; comprobar el panel y recargar.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/1.3/ejecutar.py
```

## Resultado esperado

Se abre el dashboard con sesión y el navegador conserva el acceso al recargar.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · La propietaria inició sesión a mano; se abrió /dashboard con el control «Cerrar sesión» y al recargar se mantuvo, con el listado en 200 y sin nueva petición de acceso.

- ✔ Se abre el dashboard con sesión
- ✔ Tras recargar, el panel sigue accesible sin volver a pedir credenciales

[resultado.json](resultado.json) · [consola.txt](consola.txt)
