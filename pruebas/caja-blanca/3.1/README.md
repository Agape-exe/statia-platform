# 3.1 Cobertura de ramas de lectura y contexto

- **Tipo** · caja-blanca
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Coverage.py sobre perfilado, texto, formatos, instrumentos y contexto. Suites de perfilado, formatos, instrumentos y contexto.

## Salida esperada

Todas las pruebas seleccionadas pasan y Coverage emite cobertura por archivo con ramas y líneas pendientes.

## Resultado y estado final

**PASE** · Cobertura de líneas y ramas 39% con la selección de pytest. Medición directa del proceso de ingesta: 64% en perfilado y lectura.

[consola.txt](consola.txt) · [cobertura-lectores.txt](cobertura-lectores.txt) · [consola-inicial.txt](consola-inicial.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
