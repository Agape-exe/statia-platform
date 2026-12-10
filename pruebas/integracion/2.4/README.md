# 2.4 Aislamiento RLS entre dos cuentas

- **Tipo** · integracion
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Dos sesiones reales y exclusivamente un proyecto de prueba conocido. Consultar desde la cuenta ajena y comprobar persistencia con la propietaria.

## Salida esperada

La cuenta ajena no ve el proyecto en REST ni sus archivos en FastAPI y la propietaria conserva el acceso.

## Resultado y estado final

**PASE** · En ambos sentidos, REST mostró una fila a la propietaria y cero a la otra cuenta. Archivos, contexto y resultados: 200/404.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
