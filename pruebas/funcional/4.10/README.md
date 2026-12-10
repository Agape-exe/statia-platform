# 4.10 Buscar archivos con acentos y recargar listado

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Abrir Datos con más de un archivo sintético conocido. Buscar ENCUESTA con tildes, buscar un nombre que no existe, borrar el filtro y actualizar.

## Salida esperada

La coincidencia ignora tildes y mayúsculas, el término ajeno muestra estado vacío del filtro y el listado real se recupera.

## Resultado y estado final

**PASE** · La consulta con tildes encontró solo el TSV, la búsqueda ajena mostró cero coincidencias y Actualizar recuperó los dos archivos.

[consola.txt](consola.txt) · [filtro-sin-tildes.png](filtro-sin-tildes.png) · [sin-coincidencias.png](sin-coincidencias.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/encuesta.tsv, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/b1d2ca43-5fa5-4c1a-93b6-dd329641f3cc/statia-derivado-0.parquet, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/b1d2ca43-5fa5-4c1a-93b6-dd329641f3cc/utf8_bom_barras.csv. DELETE 200, listado posterior vacío y GET directo [400, 400].
