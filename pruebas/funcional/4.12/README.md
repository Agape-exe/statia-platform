# 4.12 Filtrar y recuperar un análisis tras recargar

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

En un proyecto general con CSV de Formatos, pedir un análisis de un subconjunto conocido. Verificar el manifiesto, recargar Resultados y volver a seleccionar el filtro por conversación.

## Salida esperada

El tamaño muestral coincide con el subconjunto y el resultado reaparece en Resultados y enlaza a su conversación.

## Resultado y estado final

**PASE** · Se recuperó el manifiesto real de 5.8 (n=3, media 61,5) cargado como dato de prueba. El filtro excluyó la otra conversación, volvió a mostrar la tabla tras recargar y abrió la conversación de origen del dato de prueba. Cero turnos nuevos.

[consola.txt](consola.txt) · [observacion.png](observacion.png) · [seguimiento.txt](seguimiento.txt) · [seguimiento-observado.png](seguimiento-observado.png) · [recarga.txt](recarga.txt) · [filtro-otra-conversacion.png](filtro-otra-conversacion.png) · [filtro-tras-recargar.png](filtro-tras-recargar.png) · [origen-recuperado.png](origen-recuperado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

La [ejecución previa](consola.txt) registró el análisis y observó una espera del selector. Se conservan su captura y el [intento previo sin turno](previo-sin-turno.txt). La comprobación `--completar-filtro` carga el manifiesto real de 5.8 como dato de prueba y consulta el listado real de FastAPI sin enviar otro turno.

## Hallazgo del selector

Las dos conversaciones nuevas figuran con el mismo nombre. Añadir fecha y hora al título de la opción permitiría distinguirlas. El filtro por ID completó la prueba.
