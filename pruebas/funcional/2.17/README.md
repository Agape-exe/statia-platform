# 2.17 Confirmación y alcance del borrado

- **Tipo** · funcional
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Crear un proyecto temporal junto a un proyecto testigo de la misma ejecución. Cancelar el borrado, luego confirmar y probar el enlace antiguo.

## Salida esperada

Cancelar no elimina. Tras confirmar, desaparece solo el proyecto elegido y su enlace muestra el estado de proyecto no disponible.

## Resultado y estado final

**PASE** · Cancelar conservó el proyecto. Confirmar lo eliminó sin afectar al testigo y el enlace antiguo mostró Proyecto no disponible.

[consola.txt](consola.txt) · [enlace-eliminado.png](enlace-eliminado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
