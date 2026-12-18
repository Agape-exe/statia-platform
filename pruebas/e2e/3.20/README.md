# 3.20 Dataset sin instrumento hasta Datos

## Objetivo y trazabilidad

Tipo e2e · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py.

## Escenario y entradas

Crear una conversación de tesis, elegir No tengo instrumento y adjuntar un CSV sintético de Formatos. Ir a Datos sin usar IA.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear tesis y una conversación. Elegir No tengo instrumento. Adjuntar el CSV de 3 filas, bloquear la solicitud automática de descripción antes de que salga al proveedor y abrir Datos. Comprobar los registros y la ausencia de instrumentos. Eliminar el proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/3.20/ejecutar.py
```

## Resultado esperado

La conversación contiene un dataset listo y cero instrumentos. Datos permite abrir sus registros.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**PASE** · Selenium: 3/3 comprobaciones cumplidas.

- ✔ La conversación contiene un dataset listo y cero instrumentos
- ✔ Datos permite abrir sus tres registros y dos columnas
- ✔ No se envía ningún turno al proveedor

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 26.6 s. Video: 12.1 s, 0.28 MB. Turnos enviados al proveedor: 0. Intervención manual: ninguna. Limpieza: Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
