# 2.16 Guardar y cancelar cambios de descripción

- **Tipo** · funcional
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Edge local y cuenta principal. Guardar la descripción de un proyecto temporal, cancelar una segunda edición y recuperar la primera al recargar.

## Salida esperada

Sale PATCH al guardar. Cancelar cierra el formulario sin otro PATCH y la descripción guardada reaparece.

## Resultado y estado final

**PASE** · La descripción recortada se guardó con HTTP 200. Cancelar no envió PATCH y la edición guardada reapareció tras recargar.

[consola.txt](consola.txt) · [descripcion-persistida.png](descripcion-persistida.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
