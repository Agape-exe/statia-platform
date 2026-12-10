# 1.20 Rechazo de un token inválido

- **Tipo** · integracion
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Consultar la ruta de conversaciones de FastAPI local con una credencial Bearer inválida y con el token real de la propietaria.

## Salida esperada

La credencial inválida devuelve 401 y «Tu sesión venció. Vuelve a iniciar sesión.». La sesión válida devuelve 200 en la misma ruta.

## Resultado y estado final

**PASE** · En la misma ruta, el token inválido fue rechazado con 401 y el de la propietaria obtuvo 200.

[repeticion.txt](repeticion.txt) · [consola.txt](consola.txt) · [observacion.png](observacion.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
