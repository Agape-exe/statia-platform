# 2.20 Proyecto de tesis con contexto y análisis

## Objetivo y trazabilidad

Tipo e2e · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Permiso explícito y --autorizo-openai.

## Escenario y entradas

Crear tesis, guardar un título metodológico, adjuntar encuesta SPSS sintética y pedir descriptivos de edad con el título como referencia.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear tesis y guardar un título en Contexto. Recargar y cotejar el título. Crear conversación sin instrumento, adjuntar SAV y pedir descriptivos de edad con referencia al contexto. Recuperar Resultados y comprobar 58 válidos, 2 perdidos, media y enlace de conversación. Eliminar el proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/2.20/ejecutar.py --autorizo-openai
```

## Resultado esperado

Contexto conserva el título y el análisis de edad queda enlazado a la conversación con el número válido de observaciones.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**PASE** · Selenium: 5/5 comprobaciones cumplidas.

- ✔ Contexto conserva el título guardado
- ✔ El chat usa el título guardado como referencia
- ✔ La tabla declara 58 válidos y 2 perdidos
- ✔ La media coincide con la lectura independiente
- ✔ El análisis queda enlazado a la conversación con 58 usados y 2 excluidos

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 81.4 s. Video: 47.0 s, 0.67 MB. Turnos enviados al proveedor: 2. Intervención manual: ninguna. Limpieza: Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
