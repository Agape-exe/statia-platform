# 4.14 Volver a un libro multihoja después de recargar

- **Tipo** · e2e
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Adjuntar el XLS sintético de dos hojas, abrir la segunda hoja desde Datos, recargar el módulo y volver a abrir esa hoja y descargar el libro.

## Salida esperada

Se puede consultar la segunda hoja antes y después de recargar y se conserva la descarga original exacta.

## Resultado y estado final

**PASE** · La segunda hoja, Mediciones, tuvo los mismos registros antes y después de recargar. La descarga XLS conservó los bytes.

[consola.txt](consola.txt) · [segunda-hoja-recuperada.png](segunda-hoja-recuperada.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/4126282b-257a-42eb-aeb6-f5ee78a88239/libro_varias_hojas.xls, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/4126282b-257a-42eb-aeb6-f5ee78a88239/statia-derivado-0.parquet, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/4126282b-257a-42eb-aeb6-f5ee78a88239/statia-derivado-1.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400, 400].
