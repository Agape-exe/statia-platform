# 4.8 Error de listado y recuperación al reintentar

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Provocar una respuesta HTTP 503 en el navegador para los GET durante el montaje inicial de Datos. Después pulsar Reintentar contra el servidor local real.

## Salida esperada

Se muestra el mensaje de error y el reintento real responde 200 y recupera el estado vacío.

## Resultado y estado final

**PASE** · La respuesta 503 inyectada mostró el error. Reintentar consultó FastAPI, obtuvo 200 y recuperó el estado vacío.

[consola.txt](consola.txt) · [error-listado.png](error-listado.png) · [listado-recuperado.png](listado-recuperado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Primer intento

La primera intercepción se limitó a una solicitud y la pantalla mostró el estado vacío. Se conserva la [salida inicial](intento-inicial.txt) y su [captura](intento-inicial.png). La repetición cubre el montaje completo.
