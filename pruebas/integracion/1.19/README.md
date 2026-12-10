# 1.19 Rutas privadas sin credencial

- **Tipo** · integracion
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Uvicorn local. Consultar conversaciones, resultados, corrección y contexto de un UUID de prueba sin Authorization.

## Salida esperada

Las cuatro rutas devuelven 401 con el mensaje de sesión y sin inventar una cuenta.

## Resultado y estado final

**PASE** · Conversaciones, resultados, corrección y contexto devolvieron HTTP 401 con la indicación de iniciar sesión.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Primer arranque

Edge no abrió en el entorno restringido. Se conserva la [salida inicial](arranque-inicial.txt) y se repitió en Edge con acceso permitido.
