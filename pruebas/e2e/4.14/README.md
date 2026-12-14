# 4.14 Volver a un libro multihoja después de recargar

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/4.14).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Adjuntar el XLS sintético de dos hojas, abrir la segunda hoja desde Datos, recargar el módulo y volver a abrir esa hoja y descargar el libro.

## Procedimiento y comando

Adjuntar un XLS de dos hojas, abrir la segunda, recargar y descargar.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.14/ejecutar.py
```

## Resultado esperado

Se puede consultar la segunda hoja antes y después de recargar y se conserva la descarga original exacta.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Hoja2 mostró sus 3 filas antes y después de recargar y la descarga devolvió 5.632 bytes con la misma huella SHA-256 que el original. El XLS sintético se adjuntó por la API, porque el navegador integrado no adjunta archivos; la descarga se comparó en memoria.

- ✔ La segunda hoja se puede consultar antes de recargar
- ✔ La segunda hoja se puede consultar después de recargar
- ✔ La descarga conserva el original exacto

[resultado.json](resultado.json) · [consola.txt](consola.txt)
