# 2.19 Proyecto general con recuento verificable

## Objetivo y trazabilidad

Tipo e2e · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Permiso explícito y --autorizo-openai.

## Escenario y entradas

Crear un proyecto general desde el panel. Adjuntar la encuesta TSV sintética de Formatos, solicitar frecuencias del campo categórico y recuperar el análisis desde Resultados.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear un proyecto general y una conversación. Adjuntar la encuesta TSV de 60 filas. Solicitar frecuencias sin unificar categorías. Abrir Resultados y descargar ZIP. Comparar las frecuencias y los totales con el recuento independiente. Eliminar el proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/2.19/ejecutar.py --autorizo-openai
```

## Resultado esperado

Se presenta el modo general y las frecuencias guardadas coinciden con el recuento independiente del archivo.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**FALLA** · Selenium: 3/4 comprobaciones cumplidas. Causa: Las frecuencias guardadas coinciden con el recuento independiente del archivo El resultado mostró seis categorías y 60 válidos, pero la copia preparada recortó el espacio inicial de « cusco», como declaró la propia limitación en Resultados. No coincide exactamente con el recuento de las etiquetas del TSV.

- ✔ Se presenta el modo general
- ✘ Las frecuencias guardadas coinciden con el recuento independiente del archivo
- ✔ El análisis se recupera desde Resultados
- ✔ 60 válidos y 0 ausentes

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 68.7 s. Video: 36.8 s, 0.45 MB. Turnos enviados al proveedor: 2. Intervención manual: ninguna. Limpieza: Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
