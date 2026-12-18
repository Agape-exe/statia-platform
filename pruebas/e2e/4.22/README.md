# 4.22 Del CSV al notebook ejecutado fuera de Statia

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Permiso explícito y --autorizo-openai. Docker en ejecución para el notebook.

## Escenario y entradas

Subir descriptivo.csv (id y puntaje 10, 20, 30, 40, 60, 80), pedir media y tamaño muestral de los cuatro primeros IDs con tabla e histograma, abrir Resultados y Notebooks y ejecutar el notebook en un entorno aislado.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear proyecto, adjuntar descriptivo.csv y solicitar tabla e histograma de los primeros cuatro IDs. Comprobar Resultados. Abrir Notebooks y descargar el cuaderno. Ejecutarlo con el CSV original en un contenedor desechable y comprobar media 25, n=4 y PNG en el ZIP recalculado. Eliminar proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.22/ejecutar.py --autorizo-openai
```

## Resultado esperado

n=4 y media 25 con tolerancia 1e-8, histograma PNG válido y ZIP recalculado fuera del servidor.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**FALLA** · Selenium: 5/6 comprobaciones cumplidas. Causa: Descargar notebook de la conversación: TimeoutException El módulo Notebooks permaneció en «Cargando…» durante los 60 segundos de espera del listado, como muestra el video. No se descargó el cuaderno ni se ejecutó el contenedor.

- ✔ La respuesta incluye una tabla respaldada
- ✔ Se muestra el histograma
- ✔ La media es 25 con 4 observaciones
- ✔ Resultados recupera el registro de la conversación
- ✔ El ZIP contiene CSV, PNG válido y resumen
- ✘ Descargar notebook de la conversación: TimeoutException
- — El notebook termina fuera de Statia sin credenciales
- — n = 4 y media 25 (tolerancia 1e-8) fuera de Statia
- — Genera un histograma PNG válido y un ZIP recalculado

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 125.4 s. Video: 92.9 s, 0.52 MB. Turnos enviados al proveedor: 2. Intervención manual: ninguna. Limpieza: Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
