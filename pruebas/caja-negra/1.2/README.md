# 1.2 Límites de contraseña en registro

- **Tipo** · caja-negra
- **Área** · Acceso
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Navegador sin sesión. Mínimo configurado menos uno, mínimo exacto y confirmación diferente. Se intercepta el envío en el límite para evitar crear una cuenta.

## Salida esperada

El formulario rechaza la longitud inferior y la confirmación diferente. La longitud exacta llega a la solicitud de alta sin enviarse a Supabase.

## Resultado y estado final

**PASE** · Longitudes 7 y 8 y confirmación distinta verificadas. Se interceptó un solo POST.

[consola.txt](consola.txt) · [contraseñas-discrepantes.png](contraseñas-discrepantes.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
