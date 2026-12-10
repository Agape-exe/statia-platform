# 1.20 Rechazo de un token inválido

- **Tipo** · integracion
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Usar una credencial Bearer inválida y luego un token real de la propietaria contra la ruta de conversaciones. No se cambia la vigencia de las sesiones.

## Salida esperada

La credencial inválida devuelve 401 y la sesión válida devuelve 200 en la misma ruta.

## Resultado y estado final

**OBSERVADO** · El token inválido fue rechazado con HTTP 403 y se esperaba 401. La sesión válida obtuvo 200 en la misma ruta.

[consola.txt](consola.txt) · [observacion.png](observacion.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
