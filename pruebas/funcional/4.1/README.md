# 4.1 Corregir dataset y conservar original

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Abrir Corregir dataset en navegador con cuenta real; adjuntar archivo pequeño, revisar y solicitar una corrección explícita.

## Salida esperada

La revisión permite decidir los cambios; la descarga corregida es nueva y los bytes del original se conservan.

## Resultado y estado final

**PASE** · La corrección explícita unificó la categoría en una copia descargable y el original conservó su hash.

[consola.txt](consola.txt) · [revision-correccion.png](revision-correccion.png) · [archivo-corregido.png](archivo-corregido.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
