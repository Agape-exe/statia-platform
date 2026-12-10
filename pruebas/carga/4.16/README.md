# 4.16 Registros concurrentes con sesión y sin IA

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Ocho GET de registros con cuatro conexiones autorizadas en FastAPI local sobre un dataset conocido. Medir estado, filas, mediana y percentil 95.

## Salida esperada

Las ocho solicitudes devuelven los registros correctos y 200 y dejan sus latencias y memoria muestreada.

## Resultado y estado final

**PASE** · Ocho HTTP 200 con 20 filas idénticas, concurrencia 4, mediana 5456.9 ms, p95 8151.3 ms y pico 174.8 MiB.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/encuesta.tsv, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/9fc1c736-f9cb-4bd5-87b1-b5ffef75a381/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
