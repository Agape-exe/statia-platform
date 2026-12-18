# 3.20 Dataset sin instrumento hasta Datos

## Objetivo y trazabilidad

Tipo e2e · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py.

## Escenario y entradas

Crear una conversación de tesis, elegir No tengo instrumento y adjuntar un CSV sintético de Formatos. Ir a Datos sin usar IA.

## Procedimiento y comando

Selenium contra https://app.statia.me. Elegir No tengo instrumento, adjuntar un CSV sintético y abrir Datos. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/3.20/ejecutar.py
```

## Resultado esperado

La conversación contiene un dataset listo y cero instrumentos. Datos permite abrir sus registros.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**FALLA** · Selenium: 0/1 comprobaciones cumplidas. Causa: Elegir No tengo instrumento: TimeoutException Se completó «No tengo instrumento». El selector del campo del diálogo de renombrado no correspondía al diálogo HTML nativo y agotó la espera. No se alcanzó la carga ni la consulta en Datos.

- ✘ Elegir No tengo instrumento: TimeoutException
- — La conversación contiene un dataset listo y cero instrumentos
- — Datos permite abrir sus registros
- — No se envía ningún turno al proveedor durante la carga

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
