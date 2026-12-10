# 2.19 Proyecto general con recuento verificable

- **Tipo** · e2e
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Crear un proyecto general desde el panel. Adjuntar la encuesta TSV sintética de Formatos, solicitar frecuencias del campo categórico y recuperar el análisis desde Resultados.

## Salida esperada

Se presenta el modo general y las frecuencias guardadas coinciden con el recuento independiente del archivo.

## Resultado y estado final

**PASE** · El proyecto general guardó 6 frecuencias, 60 registros válidos y 0 ausentes, iguales al recuento TSV.

[consola.txt](consola.txt) · [frecuencias-en-resultados.png](frecuencias-en-resultados.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Presupuesto de OpenAI

La ejecución con IA requiere `--autorizar-turno` y registra el intento antes del envío. El ejecutor bloquea cualquier repetición de un caso que ya tenga un turno en el registro.

El [primer intento](previo-sin-turno.txt) se detuvo antes del envío explícito. El ejecutor bloqueó la descripción automática y la primera ejecución se interrumpió al recibir ese bloqueo. El registro de turnos permaneció en 19 en ese intento.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/8363d26a-9938-4273-9bf9-aed787c6a6c3/54a6cd37-f62d-4576-a3c8-9149e48dc7b7/encuesta.tsv, [propietaria]/8363d26a-9938-4273-9bf9-aed787c6a6c3/54a6cd37-f62d-4576-a3c8-9149e48dc7b7/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/339835e7-d2dd-40e7-a42e-582f27288808/83f95dce-7664-4b70-bc76-9713a68d13f7/encuesta.tsv, [propietaria]/339835e7-d2dd-40e7-a42e-582f27288808/83f95dce-7664-4b70-bc76-9713a68d13f7/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
