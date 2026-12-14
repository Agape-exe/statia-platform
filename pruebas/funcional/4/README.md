# 4 Explorar y descargar original

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 1.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir Datos de un proyecto con CSV de prueba. Ver perfil, registros y descargar el original.

## Procedimiento y comando

Abrir Datos de un CSV sintético, ver perfil y registros y descargar el original.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4/ejecutar.py
```

## Resultado esperado

Perfil y registros reflejan el CSV, la descarga coincide byte a byte con la entrada y la vista no usa OpenAI.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Datos mostró las 6 filas y 3 columnas de encuesta-qa.csv, puntaje con media 40, mediana 35 y desviación 26,08, grupo A/B al 50 %, y la descarga devolvió 59 bytes idénticos. La vista no envió turnos. La descarga se comparó en memoria, sin guardarla en disco.

- ✔ El perfil refleja el CSV
- ✔ Los registros reflejan el CSV
- ✔ La descarga coincide byte a byte con la entrada
- ✔ La vista no usa OpenAI

[resultado.json](resultado.json) · [consola.txt](consola.txt)
