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

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
