# 2.20 Proyecto de tesis con contexto y análisis

- **Tipo** · e2e
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Crear tesis, guardar un título metodológico, adjuntar encuesta SPSS sintética y pedir descriptivos de edad con el título como referencia.

## Salida esperada

Contexto conserva el título y el análisis de edad queda enlazado a la conversación con el número válido de observaciones.

## Resultado y estado final

**PASE** · El título guardado se recuperó y se usó en chat. El manifiesto de edad verificó 58 observaciones y 2 perdidos declarados.

[consola.txt](consola.txt) · [tesis-con-contexto.png](tesis-con-contexto.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Presupuesto de OpenAI

La ejecución con IA requiere `--autorizar-turno` y registra el intento antes del envío. El ejecutor bloquea cualquier repetición de un caso que ya tenga un turno en el registro.

El [primer intento](previo-sin-turno.txt) se detuvo antes del envío explícito. El ejecutor bloqueó la descripción automática y la primera ejecución se interrumpió al recibir ese bloqueo. El registro de turnos permaneció en 19 en ese intento.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/3cc700c8-2bcb-499b-b798-43c18cbaec59/17562ab8-51d9-46c4-b9cd-738074bc9fcd/encuesta_spss.sav, [propietaria]/3cc700c8-2bcb-499b-b798-43c18cbaec59/17562ab8-51d9-46c4-b9cd-738074bc9fcd/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/899b7eda-cc5d-4cfd-830f-9a058e59ad86/e8a2f2f6-6d82-4c64-ac2a-47e6af311760/encuesta_spss.sav, [propietaria]/899b7eda-cc5d-4cfd-830f-9a058e59ad86/e8a2f2f6-6d82-4c64-ac2a-47e6af311760/statia-derivado-0.parquet. DELETE 200, listado posterior vacío y GET directo [400, 400].
