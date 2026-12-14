# 4.19 Consultar y descargar un notebook

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 2.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir Notebooks, identificar la conversación analizada y su tipo, ver código y resultados guardados, recargar y descargar el .ipynb.

## Procedimiento y comando

Abrir Notebooks, revisar conversación, código y resultados, recargar y descargar el .ipynb.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.19/ejecutar.py
```

## Resultado esperado

La conversación analizada aparece con su tipo y la vacía no. El código y los resultados se conservan al recargar y se descarga el archivo. Sin análisis repetibles no se ofrece la descarga.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
