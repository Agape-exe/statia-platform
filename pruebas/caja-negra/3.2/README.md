# 3.2 Lectura tolerante de CSV

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.2).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Subproceso real de ingesta con UTF-8, UTF-16, Windows-1252, coma, punto y coma, tabulador, encabezados vacíos e ID 007.

## Procedimiento y comando

Subir los CSV sintéticos con sus codificaciones y separadores y leer perfil y registros.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/3.2/ejecutar.py
```

## Resultado esperado

Conserva la información, asigna nombre a columnas usadas y omite la columna vacía sin nombre; declara los ajustes.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
