# 2.11 Longitud total exacta del contexto

## Objetivo y trazabilidad

Tipo caja-negra · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/2.11).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Enviar a FastAPI ASGI dos documentos sintéticos con JSON canónico de 16.000 y 16.001 caracteres, cada campo bajo su límite, con almacenamiento doble.

## Procedimiento y comando

PUT de contexto con JSON canónico de 16.000 y 16.001 caracteres y lectura posterior.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/2.11/ejecutar.py
```

## Resultado esperado

El límite exacto devuelve 200 y el exceso devuelve 422. Se registra una sola escritura.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · 16000 caracteres → 200, 16001 → 422; queda una sola revisión.

- ✔ 16000 caracteres: 200
- ✔ 16001 caracteres: 422
- ✔ Hay una sola escritura, de 16000 caracteres

[resultado.json](resultado.json) · [consola.txt](consola.txt)
