# 3.3 Formatos estadísticos y no admitidos

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ingesta aislada con SAV, DTA, TSV, XLS y ODS de DatasetPrueba/Formatos; sin copiar archivos al repositorio.

## Salida esperada

Los cuatro formatos admitidos generan tablas; ODS es rechazado con error comprensible.

## Resultado y estado final

**PASE** · Comprobación de bordes local sin red. ================= 5 passed, 5 deselected, 1 warning in 13.78s =================

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
