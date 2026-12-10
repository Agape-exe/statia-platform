# 4.6 Ramas de exportación de resultados

- **Tipo** · caja-blanca
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medir chat_exports.py y analysis_exports.py. Añadir exportaciones de resultados sintéticos con p pequeño, nulos y Markdown escapado. Comprobar hashes para un resultado del motor histórico aislado.

## Salida esperada

Las pruebas de ZIP comprueban sus entradas. Coverage.py registra líneas y ramas por módulo.

## Resultado y estado final

**PASE** · chat_exports.py: líneas 58/58 (100.0%, base 56), ramas 20/20 (100.0%, base 18). analysis_exports.py: líneas 60/66 (90.9%, base 13), ramas 19/24 (79.2%, base 2).

[consola.txt](consola.txt) · [Líneas y ramas por archivo en JSON](cobertura.json)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
