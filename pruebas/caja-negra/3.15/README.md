# 3.15 Contenido binario con nombre CSV

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.15).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Ejecutar la ingesta sobre unos bytes binarios con cabecera PDF y extensión CSV.

## Procedimiento y comando

Subir bytes binarios con extensión CSV.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.15/ejecutar.py
```

## Resultado esperado

Rechaza con 422 y diagnóstico de contenido binario, conservando la entrada.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**FALLA** · Incumplido: Se rechaza con 422 y menciona «binarios»; No queda ningún archivo asociado. parece-tabla.csv: HTTP 201 Análisis posterior, sin repetir el caso: en el despliegue el procesamiento terminó «fallido» y el archivo quedó registrado. La misma entrada en local da «El archivo no parece de texto (contiene datos binarios). Expórtalo de nuevo como CSV o JSON.». En producción INGEST_WAIT_SECONDS=0: la subida responde 201 sin esperar al procesamiento, y docs/ARCHITECTURE.md solo promete rechazar sin dejar registro lo detectado durante esa espera.

- ✘ Se rechaza con 422 y menciona «binarios»
- ✘ No queda ningún archivo asociado

[resultado.json](resultado.json) · [consola.txt](consola.txt)
