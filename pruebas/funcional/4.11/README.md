# 4.11 Corregir dataset con formatos no admitidos

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

En Edge local, seleccionar DOC y ODS sintéticos de Formatos. Ambas solicitudes usan un servidor de prueba sin salida a OpenAI.

## Salida esperada

La API rechaza ambos formatos con indicación de formatos admitidos, no abre revisión y el original se conserva.

## Resultado y estado final

**PASE** · DOC y ODS se rechazaron con HTTP 422 antes del diagnóstico. La API no creó trabajos y los originales conservaron su SHA-256.

[consola.txt](consola.txt) · [doc-rechazado.png](doc-rechazado.png) · [ods-rechazado.png](ods-rechazado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
