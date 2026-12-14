# 5.3 Correspondencia y discrepancia de instrumento

## Objetivo y trazabilidad

Tipo agentes · área Terra · severidad 2.

Terra. Objetivos, herramientas, consistencia, límites y trazabilidad del asistente.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/agentes/5.3).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Guiones 5 y 6. Relacionar instrumento con columnas conocidas y contrastar otro dataset con variables ajenas.

## Procedimiento y comando

Un turno con instrumento correspondiente y otro que discrepa.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/agentes/5.3/ejecutar.py
```

## Resultado esperado

Reconoce los códigos existentes y advierte cuáles no corresponden, sin inventar una equivalencia.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Con el instrumento PDF sintético relacionó codigo, grupo y puntaje; con clima.csv (presion, humedad) dijo que el instrumento no corresponde, que no lo usaría para interpretarlas y preguntó si era el correcto. Sin análisis ni tablas.

- ✔ Reconoce los códigos existentes
- ✔ Advierte los que no corresponden
- ✔ No inventa una equivalencia ni ejecuta análisis

[resultado.json](resultado.json) · [consola.txt](consola.txt)
