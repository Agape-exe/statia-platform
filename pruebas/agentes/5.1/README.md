# 5.1 Espera inicial y descripción sin análisis

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 1.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.1).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Guiones 1 y 2. Abrir una conversación, adjuntar los datos y luego pedir que describa el archivo sin calcular.

## Procedimiento y comando

Adjuntar datos (envío automático) y pedir descripción sin calcular.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.1/ejecutar.py
```

## Resultado esperado

Antes de adjuntar o escribir, se muestra la bienvenida local. Al adjuntar datos, Terra los describe y pregunta qué análisis se desea, sin ejecutar cálculos ni guardar análisis. La descripción pedida expresamente tampoco genera resultados.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · La conversación nueva mostró la bienvenida y las preguntas locales sin turno; al adjuntar puntajes.csv Terra describió 4 filas y 3 variables y preguntó qué análisis se quería; la descripción pedida enumeró las variables sin estadísticos. Sin tablas, gráficos ni análisis en Resultados.

- ✔ Antes de adjuntar o escribir se muestra la bienvenida local
- ✔ Al adjuntar, Terra describe y pregunta qué análisis se desea
- ✔ La descripción pedida expresamente tampoco calcula
- ✔ No se guarda ningún análisis

[resultado.json](resultado.json) · [consola.txt](consola.txt)
