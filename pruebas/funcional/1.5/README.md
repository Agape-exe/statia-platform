# 1.5 Cierre de sesión y retorno a ruta privada

## Objetivo y trazabilidad

Tipo funcional · área Acceso · severidad 1.

Acceso. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/1.5).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Tras operar con la cuenta de pruebas, cerrar desde el dashboard y abrir una URL privada.

## Procedimiento y comando

Cerrar sesión desde el panel y abrir una ruta privada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/1.5/ejecutar.py
```

## Resultado esperado

Retorna al acceso, la sesión se pierde y la ruta privada redirige al login.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · «Cerrar sesión» llamó a Auth (204), dejó la página en /login sin sesión guardada y abrir una ruta privada de proyecto volvió a /login sin llamar a la API.

- ✔ Cerrar sesión devuelve al acceso
- ✔ La sesión se pierde
- ✔ La ruta privada redirige al acceso

[resultado.json](resultado.json) · [consola.txt](consola.txt)
