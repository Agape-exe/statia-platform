# 4.7 Estados vacíos de Datos y Resultados

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 2.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.7).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Proyecto nuevo sin archivos ni análisis: abrir Datos y Resultados en la web publicada.

## Procedimiento y comando

Abrir Datos y Resultados de un proyecto sin archivos.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.7/ejecutar.py
```

## Resultado esperado

Los dos muestran el mensaje vacío correspondiente y no ofrecen contenido inexistente.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · En un proyecto sin archivos, Datos mostró «Aún no hay archivos…» y Resultados «Aún no hay resultados», sin elementos descargables ni tarjetas.

- ✔ Datos muestra el mensaje de que no hay archivos
- ✔ Resultados muestra el mensaje de que no hay resultados
- ✔ Ninguno ofrece contenido inexistente

[resultado.json](resultado.json) · [consola.txt](consola.txt)
