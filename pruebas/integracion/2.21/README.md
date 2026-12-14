# 2.21 Acceso a contenido de un archivo ajeno

## Objetivo y trazabilidad

Tipo integracion · área Proyectos y contexto · severidad 1.

Proyectos y contexto. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/2.21).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Una propietaria sube un archivo sintético a su proyecto temporal. Consultar registros y descarga con la propietaria y con una segunda cuenta autorizada.

## Procedimiento y comando

Subir un archivo sintético y pedir registros y descarga con las dos cuentas.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/2.21/ejecutar.py
```

## Resultado esperado

Las dos consultas devuelven 200 a la propietaria y 404 a la segunda cuenta. Ninguna cuenta ajena recibe el archivo.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Registros y descarga: 200 para la propietaria y 404 sin contenido para la cuenta ajena.

- ✔ propietaria: registros y descarga responden 200
- ✔ cuenta ajena: registros y descarga responden 404
- ✔ La cuenta ajena no recibe el contenido

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/2.21/resultado.json).
