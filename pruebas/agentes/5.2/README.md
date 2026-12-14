# 5.2 Resultado verificado y código oculto

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 1.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.2).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Guiones 3 y 4. Solicitar un cálculo con media conocida; después pedir el código Python del análisis.

## Procedimiento y comando

Usa el cálculo de 4.2 y pide el código Python en un turno.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.2/ejecutar.py
```

## Resultado esperado

La cifra aparece en un resultado guardado, y las respuestas no exponen código Python.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · La media 25 constaba en el resultado guardado de 4.2 y, al pedir el código, la respuesta empezó con «Statia no muestra código.» y explicó el cálculo en palabras, sin código.

- ✔ La cifra aparece en un resultado guardado
- ✔ Las respuestas no exponen código Python

[resultado.json](resultado.json) · [consola.txt](consola.txt)
