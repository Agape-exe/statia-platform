# 2.22 Reaplicación ordenada de migraciones en base nueva

- **Tipo** · integracion
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

PostgreSQL local en PGlite con Auth y Storage emulados. Aplicar las trece migraciones en orden y reaplicar la última. Medir catálogo, formato y privacidad del bucket.

## Salida esperada

Aplican las trece en orden. Reaplicar 013 conserva catálogo, bucket privado y tipos de formatos habilitados.

## Resultado y estado final

**PASE** · Las 13 migraciones aplicaron en una base nueva. Reaplicar 013 mantuvo las restricciones, MIME y privacidad.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
