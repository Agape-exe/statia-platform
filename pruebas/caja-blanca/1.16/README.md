# 1.16 Ramas de validación de sesión

- **Tipo** · caja-blanca
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Medir app/core/auth.py con cobertura de ramas. Comparar una selección base con ramas de configuración ausente, red y cierre de sesión con un doble.

## Salida esperada

Coverage.py registra líneas y ramas por separado. Los casos añadidos pasan.

## Resultado y estado final

**PASE** · auth.py: líneas 28/28 (100.0%, base 17), ramas 4/4 (100.0%, base 1).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
