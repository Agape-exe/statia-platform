# 2.2 Límites del contrato de contexto

- **Tipo** · caja-negra
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

PUT de contexto con servidor ASGI y almacenamiento de prueba: 2000/2001 caracteres, 20/21 ítems, documento >16000 y confirmación omitida o falsa.

## Salida esperada

El límite válido se guarda; los casos que exceden límites o carecen de confirmación devuelven 422 sin cambiar la revisión guardada.

## Resultado y estado final

**PASE** · Comprobación de bordes local sin red. ================= 1 passed, 9 deselected, 1 warning in 6.43s ==================

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
