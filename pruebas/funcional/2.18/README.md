# 2.18 Tipo bloqueado al editar

- **Tipo** · funcional
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Editar un proyecto general en el dashboard. Revisar ambos radios, guardar cambios de descripción y abrir el proyecto.

## Salida esperada

Los dos radios están deshabilitados, la solicitud PATCH omite project_type y el proyecto general sigue sin Contexto.

## Resultado y estado final

**PASE** · Ambos radios quedaron deshabilitados. El PATCH omitió el tipo y el proyecto siguió en modo general.

[consola.txt](consola.txt) · [tipo-bloqueado.png](tipo-bloqueado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
