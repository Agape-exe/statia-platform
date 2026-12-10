# 2.11 Longitud total exacta del contexto

- **Tipo** · caja-negra
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Enviar a FastAPI ASGI dos documentos sintéticos con JSON canónico de 16.000 y 16.001 caracteres, cada campo bajo su límite, con almacenamiento doble.

## Salida esperada

El límite exacto devuelve 200 y el exceso devuelve 422. Se registra una sola escritura.

## Resultado y estado final

**PASE** · pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. JSON del contexto de 16000 caracteres → HTTP 200 JSON del contexto de 16001 caracteres → HTTP 422

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
