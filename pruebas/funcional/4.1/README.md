# 4.1 Corregir dataset y conservar original

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 1.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.1).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Abrir Corregir dataset en navegador con cuenta real; adjuntar archivo pequeño, revisar y solicitar una corrección explícita.

## Procedimiento y comando

Corregir dataset: diagnóstico y aplicación explícita (dos operaciones de corrección).

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.1/ejecutar.py
```

## Resultado esperado

La revisión permite decidir los cambios; la descarga corregida es nueva y los bytes del original se conservan.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El diagnóstico propuso igualar NORTE a Norte sin aplicarlo; al marcarlo y corregir se descargó regiones-corregido.csv con ese único cambio y la lista de cambios (1 celda). El original enviado no cambió y no se guarda en el proyecto.

- ✔ La revisión permite decidir los cambios
- ✔ La descarga corregida es un archivo nuevo
- ✔ Los bytes del original se conservan

[resultado.json](resultado.json) · [consola.txt](consola.txt)
