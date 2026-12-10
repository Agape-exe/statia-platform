# 2.23 Permisos de borrado de objetos en PostgreSQL

- **Tipo** · integracion
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

PGlite y dos usuarios sintéticos. Probar la política de borrado de Storage sobre un objeto de la cuenta propietaria y otro intento desde cuenta distinta.

## Salida esperada

La cuenta ajena borra cero filas. La propietaria recupera y elimina solo su objeto y el bucket queda sin ese objeto.

## Resultado y estado final

**PASE** · En PostgreSQL local, la cuenta ajena borró cero filas. La propietaria borró una y confirmó su ausencia.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
