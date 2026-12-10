# 1.7 Pantalla de acceso desde Datos sin sesión

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Abrir una URL profunda de Datos con un ID sintético en Edge, con un contexto de navegador sin sesión.

## Salida esperada

Redirige a /login y muestra título, campos, botón habilitado y enlace a registro.

## Resultado y estado final

**PASE** · Una URL profunda de Datos redirigió a /login. El formulario, el acceso al registro y los campos requeridos estuvieron visibles.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt) · [acceso.png](acceso.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
