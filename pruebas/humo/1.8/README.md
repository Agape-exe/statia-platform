# 1.8 Disponibilidad de Supabase Auth

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Consultar los ajustes públicos de Auth con la clave publicable del entorno local de pruebas.

## Salida esperada

Auth devuelve HTTP 200 y declara habilitado el acceso por correo.

## Resultado y estado final

**PASE** · Supabase Auth respondió HTTP 200 y confirmó que el proveedor de correo está habilitado.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
