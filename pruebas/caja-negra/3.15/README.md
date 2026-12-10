# 3.15 Contenido binario con nombre CSV

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ejecutar la ingesta sobre unos bytes binarios con cabecera PDF y extensión CSV.

## Salida esperada

Rechaza con 422 y diagnóstico de contenido binario, conservando la entrada.

## Resultado y estado final

**PASE** · pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. Contenido binario con extensión CSV → 422: El archivo no parece de texto (contiene datos binarios). Expórtalo de nuevo como CSV o JSON.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
