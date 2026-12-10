# 1.1 Equivalencias de inicio de sesión

- **Tipo** · caja-negra
- **Área** · Acceso
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Navegador sin sesión. Correo vacío e inválido, contraseña vacía y credencial incorrecta de la cuenta autorizada.

## Salida esperada

Validación en español, sin solicitud remota para entradas inválidas; Supabase rechaza la contraseña incorrecta sin abrir sesión.

## Resultado y estado final

**PASE** · Tres equivalencias se rechazaron localmente y Supabase rechazó una contraseña incorrecta con HTTP 400.

[consola.txt](consola.txt) · [validacion-local.png](validacion-local.png) · [credencial-rechazada.png](credencial-rechazada.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
