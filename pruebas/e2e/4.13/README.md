# 4.13 Corrección de un formato convertible y descarga XLSX

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/4.13).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Revisar un SAV sintético, elegir un cambio, descargar XLSX y comprobar la hoja Etiquetas y el original intacto. Diagnóstico y aplicación requieren dos turnos de corrección.

## Procedimiento y comando

Corregir un SAV sintético y descargar XLSX (dos operaciones de corrección).

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.13/ejecutar.py
```

## Resultado esperado

Se descarga una copia XLSX con etiquetas y cambio explícito y el original queda intacto.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El diagnóstico no propuso cambios (distrito estaba limpio) y se pidió uno a mano; el XLSX trajo Datos (60 filas) y Etiquetas con los perdidos, cambió solo 23 celdas de distrito (coincide celda a celda con el cálculo independiente) y el SAV conservó su hash.

- ✔ Se descarga una copia XLSX con hojas Datos y Etiquetas
- ✔ La copia lleva las etiquetas y los perdidos declarados
- ✔ Cambia solo lo pedido
- ✔ El original queda intacto

[resultado.json](resultado.json) · [consola.txt](consola.txt)
