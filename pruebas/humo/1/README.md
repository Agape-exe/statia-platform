# 1 Arranque y protección mínima

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

API y navegador local. GET /health, pantalla de acceso y ruta privada sin sesión.

## Salida esperada

HTTP 200 con status ok, la pantalla de acceso carga, una ruta privada devuelve 401 y el navegador redirige a /login.

## Resultado y estado final

**PASE** · Salud HTTP 200, ruta privada HTTP 401 y redirección a /login verificada en Edge.

[consola.txt](consola.txt) · [acceso-local.png](acceso-local.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
