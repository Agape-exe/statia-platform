# 1.9 Lectura mínima de BD y Storage

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Obtener sesión con la cuenta de pruebas y listar una fila de proyectos propia y un objeto del bucket privado como máximo.

## Salida esperada

REST y Storage devuelven HTTP 200 y listas JSON; una lista vacía es válida.

## Resultado y estado final

**PASE** · La cuenta de pruebas obtuvo HTTP 200 en el listado mínimo de proyectos y en el listado privado de Storage.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
