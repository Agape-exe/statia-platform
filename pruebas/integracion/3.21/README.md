# 3.21 Objeto privado en Supabase Storage

- **Tipo** · integracion
- **Área** · Ingesta e instrumentos
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Subir un dataset sintético desde Statia local. Leer el objeto exacto con la propietaria, una cuenta ajena y desde la ruta pública. Limpiar solo los objetos de esta ejecución.

## Salida esperada

La propietaria recibe contenido idéntico al original y la lectura ajena y pública se deniegan. La API confirma la eliminación de los objetos creados.

## Resultado y estado final

**PASE** · Storage devolvió los bytes originales a la propietaria con 200 y rechazó la cuenta ajena (400) y la lectura pública (400).

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/encuesta.tsv, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
