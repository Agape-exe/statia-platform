# 2.18 Tipo bloqueado al editar

## Objetivo y trazabilidad

Tipo funcional · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/2.18).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Editar un proyecto general en el dashboard. Revisar ambos radios, guardar cambios de descripción y abrir el proyecto.

## Procedimiento y comando

Editar un proyecto general y revisar los radios de tipo.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/2.18/ejecutar.py
```

## Resultado esperado

Los dos radios están deshabilitados, la solicitud PATCH omite project_type y el proyecto general sigue sin Contexto.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
