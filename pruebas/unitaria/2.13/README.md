# 2.13 Servicio frontend de cambios a CSV

- **Tipo** · unitaria
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ejecutar la unidad que importa changesCsv real desde services/correction, con entradas sintéticas.

## Salida esperada

El CSV escapa comillas y evita que queden fórmulas activas; Vitest informa el recuento.

## Resultado y estado final

**PASE** · Vitest · aprobadas 1.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
