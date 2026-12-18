# 4.14 Volver a un libro multihoja después de recargar

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py.

## Escenario y entradas

Adjuntar el XLS sintético de dos hojas, abrir la segunda hoja desde Datos, recargar el módulo y volver a abrir esa hoja y descargar el libro.

## Procedimiento y comando

Selenium contra https://app.statia.me. Adjuntar un XLS de dos hojas, abrir la segunda, recargar y descargar. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.14/ejecutar.py
```

## Resultado esperado

Se puede consultar la segunda hoja antes y después de recargar y se conserva la descarga original exacta.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**PASE** · Selenium: 4/4 comprobaciones cumplidas.

- ✔ La segunda hoja se puede consultar antes de recargar
- ✔ La segunda hoja se puede consultar después de recargar
- ✔ La descarga conserva el original exacto
- ✔ No se envía ningún turno al proveedor

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
