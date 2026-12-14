# 2.16 Guardar y cancelar cambios de descripción

## Objetivo y trazabilidad

Tipo funcional · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/2.16).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Edge local y cuenta principal. Guardar la descripción de un proyecto temporal, cancelar una segunda edición y recuperar la primera al recargar.

## Procedimiento y comando

Guardar una descripción, cancelar una segunda edición y recargar.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/2.16/ejecutar.py
```

## Resultado esperado

Sale PATCH al guardar. Cancelar cierra el formulario sin otro PATCH y la descripción guardada reaparece.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Se guardó «Descripción uno» con un PATCH 200; la segunda edición cancelada no envió ninguno y tras recargar el formulario mostró la primera.

- ✔ Al guardar sale un PATCH
- ✔ Cancelar cierra el formulario sin otro PATCH
- ✔ La descripción guardada reaparece al recargar

[resultado.json](resultado.json) · [consola.txt](consola.txt)
