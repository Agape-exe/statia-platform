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

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
