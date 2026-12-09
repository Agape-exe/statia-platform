# 1.3 Inicio de sesión confirmado

- **Tipo** · funcional
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Navegador, Supabase real y primera cuenta autorizada.

## Salida esperada

Se abre el dashboard con sesión y el navegador conserva el acceso al recargar.

## Resultado y estado final

**PASE** · Supabase Auth respondió 200 y el dashboard siguió accesible tras recargar.

[consola.txt](consola.txt) · [dashboard.png](dashboard.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
