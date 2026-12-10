# 4.3 Ingesta y consulta con datos grandes

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Medidor existente con tres tamaños: 1700, 6300 y 200000 filas al tope de 25 MiB; medir también el escenario de 1000 columnas.

## Salida esperada

Registra latencia y RSS del proceso hijo y combinado. Los CSV angostos generan perfil, última página y exploración; verificar el comportamiento de la tabla ancha.

## Resultado y estado final

**OBSERVADO** · tesis-1700: 2.7 s y 130.2 MiB de RSS combinado; última página 50 filas, exploración correcta. tesis-6300: 3.7 s y 136.8 MiB de RSS combinado; última página 50 filas, exploración correcta. 25m: 28.7 s y 232.6 MiB de RSS combinado; última página 50 filas, exploración correcta. 1000col: Statia no pudo interpretar su estructura como tabla..

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
