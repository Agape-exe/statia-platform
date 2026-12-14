# 3.20 Dataset sin instrumento hasta Datos

## Objetivo y trazabilidad

Tipo e2e · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/3.20).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Crear una conversación de tesis, elegir No tengo instrumento y adjuntar un CSV sintético de Formatos. Ir a Datos sin usar IA.

## Procedimiento y comando

Elegir No tengo instrumento, adjuntar un CSV sintético y abrir Datos.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/3.20/ejecutar.py
```

## Resultado esperado

La conversación contiene un dataset listo y cero instrumentos. Datos permite abrir sus registros.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
