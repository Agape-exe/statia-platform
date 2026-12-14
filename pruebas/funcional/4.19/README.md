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

**PASE** · Notebooks listó solo la conversación analizada (1 análisis, Descriptivos), no la vacía; mostró código y resultados guardados, los conservó al recargar y entregó Media_e_histograma_del_puntaje.ipynb (187.616 bytes). El estado vacío sin descarga se comprobó en 4.23. La rama de análisis irrepetible no se puede provocar en el despliegue y queda cubierta por 4.25 en local.

- ✔ La conversación analizada aparece con su tipo y la vacía no
- ✔ El código y los resultados guardados se ven y se conservan al recargar
- ✔ Se descarga el .ipynb
- ✔ Sin análisis no se ofrece la descarga

[resultado.json](resultado.json) · [consola.txt](consola.txt)
