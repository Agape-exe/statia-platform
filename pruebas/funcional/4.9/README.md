# 4.9 Descarga original de un instrumento Excel

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 1.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.9).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Adjuntar un XLSForm sintético como instrumento desde una conversación de tesis y descargarlo en Datos.

## Procedimiento y comando

Adjuntar un XLSForm sintético como instrumento y descargarlo en Datos.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.9/ejecutar.py
```

## Resultado esperado

El instrumento aparece con su rol y la descarga Excel coincide byte a byte con el original.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
