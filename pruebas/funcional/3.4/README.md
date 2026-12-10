# 3.4 Adjuntar instrumento y dataset

- **Tipo** · funcional
- **Área** · Ingesta e instrumentos
- **Severidad** · 1

## Escenario, datos de entrada y entorno

En una conversación de tesis, adjuntar instrumento y CSV de prueba desde el clip, sin envío al proveedor durante este caso.

## Salida esperada

Ambos archivos se asocian, quedan listos y aparecen con sus roles; el dataset está disponible en Datos.

## Resultado y estado final

**PASE** · DOCX y CSV asociados con roles distintos. El CSV quedó perfilado con cuatro filas y apareció en Datos.

[consola.txt](consola.txt) · [instrumento-y-dataset.png](instrumento-y-dataset.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
