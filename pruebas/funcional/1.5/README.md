# 1.5 Cierre de sesión y retorno a ruta privada

- **Tipo** · funcional
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Tras operar con la cuenta de pruebas, cerrar desde el dashboard y abrir una URL privada.

## Salida esperada

Retorna al acceso, la sesión se pierde y la ruta privada redirige al login.

## Resultado y estado final

**PASE** · La interfaz cerró la sesión y bloqueó el acceso posterior al dashboard.

[consola.txt](consola.txt) · [cierre-de-sesion.png](cierre-de-sesion.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
