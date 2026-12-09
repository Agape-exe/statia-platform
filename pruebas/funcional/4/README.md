# 4 Explorar y descargar original

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Abrir Datos de un proyecto con CSV de prueba. Ver perfil, registros y descargar el original.

## Salida esperada

Perfil y registros reflejan el CSV, la descarga coincide byte a byte con la entrada y la vista no usa OpenAI.

## Resultado y estado final

**PASE** · Datos mostró la columna puntaje y el valor 40. La descarga original coincidió byte a byte.

[consola.txt](consola.txt) · [datos-y-registros.png](datos-y-registros.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
