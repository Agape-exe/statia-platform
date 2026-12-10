# 1.12 Disponibilidad pública de API y aplicación

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Ejecutar solo dos GET sin credenciales ni redirecciones, uno a https://api.statia.me/health y otro a https://app.statia.me.

## Salida esperada

Salud HTTP 200 con status ok y aplicación HTTP 200 con contenido HTML.

## Resultado y estado final

**PASE** · GET de salud público devolvió HTTP 200 con status ok. GET de app.statia.me devolvió HTTP 200 con HTML.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
