# 3.14 CSV con encabezados y sin registros

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.14).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

CSV con dos encabezados y ninguna fila de datos subido por la API publicada.

## Procedimiento y comando

Subir un CSV con encabezados y sin filas.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.14/ejecutar.py
```

## Resultado esperado

Informa que no hay registros y no genera un perfil con filas inexistentes.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**FALLA** · Incumplido: Informa que no hay registros. Se guardó sin vista previa: Análisis posterior, sin repetir el caso: en el despliegue el procesamiento terminó «fallido» y el archivo quedó registrado; el texto «sin vista previa» de arriba es un error de lectura del arnés y no se capturó el mensaje. La misma entrada en local da «La tabla no contiene registros.». En producción INGEST_WAIT_SECONDS=0: la subida responde 201 sin esperar al procesamiento, y docs/ARCHITECTURE.md solo promete rechazar sin dejar registro lo detectado durante esa espera.

- ✘ Informa que no hay registros
- ✔ No genera un perfil con filas inexistentes

[resultado.json](resultado.json) · [consola.txt](consola.txt)
