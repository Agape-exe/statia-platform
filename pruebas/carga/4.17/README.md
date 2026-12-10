# 4.17 Exploración inicial y repetida

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Cuatro GET de exploración del mismo derivado recién subido. Medir primera llamada, repetidas y RSS del árbol local de procesos.

## Salida esperada

Todas las consultas devuelven el mismo perfil y se registran tiempos y memoria. No hay umbral de aceleración.

## Resultado y estado final

**PASE** · Cuatro perfiles idénticos con HTTP 200. Primera consulta 2162.8 ms, mediana de repetición 940.1 ms y pico 176.5 MiB.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/76f53755-05da-416e-a2b0-a86b402495b2/fechas_ambiguas.csv, [propietaria]/b1377662-3e84-48c3-8481-21dd31ad9b34/76f53755-05da-416e-a2b0-a86b402495b2/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
