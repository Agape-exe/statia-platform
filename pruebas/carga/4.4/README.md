# 4.4 Concurrencia HTTP sin OpenAI

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Treinta solicitudes locales con diez usuarios concurrentes, a salud y a lista de archivos sin credencial.

## Salida esperada

Códigos esperados 200 y 401; medir mediana, p95 y RSS de Uvicorn. No se aplica un SLA externo.

## Resultado y estado final

**PASE** · 15 HTTP 200 y 15 HTTP 401; mediana 16.8 ms, p95 395.1 ms, RSS muestreado 89.4 MiB.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
