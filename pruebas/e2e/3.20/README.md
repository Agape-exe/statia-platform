# 3.20 Dataset sin instrumento hasta Datos

- **Tipo** · e2e
- **Área** · Ingesta e instrumentos
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Crear una conversación de tesis, elegir No tengo instrumento y adjuntar un CSV sintético de Formatos. Ir a Datos sin usar IA.

## Salida esperada

La conversación contiene un dataset listo y cero instrumentos. Datos permite abrir sus registros.

## Resultado y estado final

**PASE** · La opción No tengo instrumento dejó un solo dataset listo y los registros de peso se abrieron en Datos.

[consola.txt](consola.txt) · [dataset-sin-instrumento.png](dataset-sin-instrumento.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/3e7513a4-7b27-4bc1-9037-752a30055697/34412f0d-aea1-414b-a9e0-3eec77912b4c/coma_decimal.csv, [propietaria]/3e7513a4-7b27-4bc1-9037-752a30055697/34412f0d-aea1-414b-a9e0-3eec77912b4c/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
