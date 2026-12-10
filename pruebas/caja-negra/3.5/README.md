# 3.5 Límite de tamaño de carga

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Corriente multipart a través del lector real con max_file_bytes configurado; probar límite exacto y un byte por encima.

## Salida esperada

El límite se admite y el exceso se rechaza con 413 y mensaje legible; no se persiste.

## Resultado y estado final

**PASE** · Comprobación de bordes local sin red. ================= 1 passed, 9 deselected, 1 warning in 4.06s ==================

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
