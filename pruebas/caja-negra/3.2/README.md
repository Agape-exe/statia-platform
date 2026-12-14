# 3.2 Lectura tolerante de CSV

## Objetivo y trazabilidad

Tipo caja-negra · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/3.2).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

CSV sintéticos en UTF-8, UTF-16 y Windows-1252, con coma, punto y coma y tabulador, encabezados vacíos e ID 007, subidos por la API publicada.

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

**PASE** · Los tres CSV se leyeron con sus codificaciones y separadores, con ajustes declarados y originales intactos.

- ✔ utf-8: dos filas y la columna sin nombre con datos recibe columna_3
- ✔ utf-8: conserva 007, 012 y las tildes
- ✔ utf-8: declara los ajustes
- ✔ utf-8: el original se conserva
- ✔ utf-16: dos filas y la columna sin nombre con datos recibe columna_3
- ✔ utf-16: conserva 007, 012 y las tildes
- ✔ utf-16: declara los ajustes
- ✔ utf-16: el original se conserva
- ✔ cp1252: dos filas y la columna sin nombre con datos recibe columna_3
- ✔ cp1252: conserva 007, 012 y las tildes
- ✔ cp1252: declara los ajustes
- ✔ cp1252: el original se conserva

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/caja-negra/3.2/resultado.json).
