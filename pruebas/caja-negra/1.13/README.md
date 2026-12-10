# 1.13 Sintaxis de correo y contraseña vacía

- **Tipo** · caja-negra
- **Área** · Acceso
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Formulario local con arroba doble, dominio sin punto, espacio interno y correo válido con etiqueta pero contraseña vacía.

## Salida esperada

Validaciones locales en español. Cero solicitudes de autenticación.

## Resultado y estado final

**PASE** · Tres sintaxis inválidas de correo y una contraseña vacía con correo válido fueron rechazadas localmente en español.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt) · [validacion-enmascarada.png](validacion-enmascarada.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
