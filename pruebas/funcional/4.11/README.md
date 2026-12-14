# 4.11 Corregir dataset con formatos no admitidos

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 2.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.11).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

En Edge local, seleccionar DOC y ODS sintéticos de Formatos. Ambas solicitudes usan un servidor de prueba sin salida a OpenAI.

## Procedimiento y comando

Elegir DOC y ODS sintéticos en Corregir dataset.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.11/ejecutar.py
```

## Resultado esperado

La API rechaza ambos formatos con indicación de formatos admitidos, no abre revisión y el original se conserva.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
