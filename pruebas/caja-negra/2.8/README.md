# 2.8 Nombre de proyecto vacío o con espacios

- **Tipo** · caja-negra
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Abrir la creación de proyecto general en Edge local. Probar nombre vacío y nombre formado solo por espacios.

## Salida esperada

Ambos muestran la validación de longitud y no se hace un alta.

## Resultado y estado final

**PASE** · El formulario rechazó el nombre vacío y el formado solo por espacios sin enviar un alta.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt) · [nombre-vacio.png](nombre-vacio.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
