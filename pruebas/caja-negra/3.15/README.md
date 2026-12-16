# 3.15 Contenido binario con nombre CSV

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Bytes binarios con cabecera PDF y extensión CSV subidos por la API publicada.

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

**PASE** · parece-tabla.csv: HTTP 422 · El archivo no parece de texto (contiene datos binarios). Expórtalo de nuevo como CSV o JSON.

- ✔ Se rechaza con 422 y menciona «binarios»
- ✔ No queda ningún archivo asociado

[resultado.json](resultado.json) · [consola.txt](consola.txt)
