# 1.18 Cerrar sesión y retomar una conversación

- **Tipo** · e2e
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Cuenta principal y conversación de prueba renombrada. Cerrar sesión, abrir su enlace directo y entrar de nuevo desde Edge local.

## Salida esperada

El enlace privado queda protegido tras salir y la conversación con su título vuelve a estar disponible al entrar de nuevo.

## Resultado y estado final

**PASE** · Sin sesión el enlace redirigió al login. Tras volver a entrar, se recuperó la misma conversación con su título guardado.

[consola.txt](consola.txt) · [conversacion-recuperada.png](conversacion-recuperada.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
