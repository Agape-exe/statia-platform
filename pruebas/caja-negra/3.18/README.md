# 3.18 Dataset ARFF no admitido

- **Tipo** · caja-negra
- **Área** · Ingesta e instrumentos
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Entregar una muestra mínima de ARFF a la ingesta local con la extensión correspondiente.

## Salida esperada

Responde 422 y sugiere formatos admitidos.

## Resultado y estado final

**PASE** · pytest ejecutó 1 aprobadas, 0 fallidas, 0 errores y 0 omitidas. ARFF → 422: Usa CSV, TSV, Excel (XLSX o XLS), JSON, SPSS (SAV) o Stata (DTA) para datasets, y PDF, DOCX o Excel (XLSX o XLS) para instrumentos.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
