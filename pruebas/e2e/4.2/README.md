# 4.2 Chat, análisis y descarga de resultados

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Permiso explícito y --autorizo-openai.

## Escenario y entradas

Pedir en la web publicada descriptivos y un histograma sobre una columna con media conocida, abrir Resultados y descargar el ZIP.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear proyecto general y conversación. Adjuntar descriptivo.csv y pedir media y n de los cuatro primeros IDs, tabla e histograma. Comprobar el gráfico cargado en el chat. Recuperar Resultados; descargar ZIP y cotejar media 25, n=4, PNG y resumen. Eliminar proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.2/ejecutar.py --autorizo-openai
```

## Resultado esperado

La respuesta incluye tabla respaldada, media esperada e histograma. Resultados recupera el registro de la conversación y el ZIP contiene CSV, PNG y resumen.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**FALLA** · Selenium: 4/5 comprobaciones cumplidas. Causa: Se muestra el histograma El video (aprox. 37–38 s) muestra el histograma de puntaje con título «Distribución de puntaje». El script verificó que la imagen cargó, pero exigió literalmente «histograma» en el texto alternativo. Se conserva el fallo de la aserción automática; la tabla, las cifras y el ZIP cumplen.

- ✔ La respuesta incluye una tabla respaldada
- ✘ Se muestra el histograma
- ✔ La media es 25 con 4 observaciones
- ✔ Resultados recupera el registro de la conversación
- ✔ El ZIP contiene CSV, PNG válido y resumen

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 80.3 s. Video: 45.0 s, 0.50 MB. Turnos enviados al proveedor: 2. Intervención manual: ninguna. Limpieza: Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
