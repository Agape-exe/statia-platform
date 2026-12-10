# 2.21 Acceso a contenido de un archivo ajeno

- **Tipo** · integracion
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Una propietaria sube un archivo sintético a su proyecto temporal. Consultar registros y descarga con la propietaria y con una segunda cuenta autorizada.

## Salida esperada

Las dos consultas devuelven 200 a la propietaria y 404 a la segunda cuenta. Ninguna cuenta ajena recibe el archivo.

## Resultado y estado final

**PASE** · La propietaria obtuvo 200 en registros y descarga. La segunda cuenta obtuvo 404 en ambas rutas.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/encuesta.tsv, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
