# 1.10 Primer listado del panel tras autenticarse

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Entrar desde Edge local con la cuenta autorizada y observar el GET de proyectos del panel al iniciar sesión.

## Salida esperada

Auth y el listado devuelven HTTP 200, el panel carga y muestra el control de sesión.

## Resultado y estado final

**PASE** · El inicio de sesión abrió el panel. La consulta de proyectos del navegador devolvió HTTP 200 y el control de sesión apareció.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt) · [panel-enmascarado.png](panel-enmascarado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
