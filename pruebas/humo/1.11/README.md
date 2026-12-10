# 1.11 Presencia de la clave de OpenAI

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Leer la configuración de OpenAI del entorno local y registrar solo si hay un valor.

## Salida esperada

La variable está configurada. No se imprime el valor ni se llama al proveedor.

## Resultado y estado final

**PASE** · La clave de OpenAI está configurada. La comprobación leyó su presencia y realizó cero solicitudes.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
