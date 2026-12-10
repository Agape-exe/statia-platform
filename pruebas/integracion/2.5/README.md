# 2.5 Migraciones y políticas en PostgreSQL local

- **Tipo** · integracion
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Runner Node y PGlite con migraciones SQL de Supabase, usuarios sintéticos y políticas de proyectos, contexto, chat y Storage.

## Salida esperada

Las comprobaciones SQL pasan; documentan el esquema local.

## Resultado y estado final

**PASE** · PostgreSQL local con PGlite. ℹ tests 11 · ℹ pass 11 · ℹ fail 0

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
