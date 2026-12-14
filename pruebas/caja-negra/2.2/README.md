# 2.2 Límites del contrato de contexto

## Objetivo y trazabilidad

Tipo caja-negra · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/2.2).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

PUT de contexto contra la API publicada en un proyecto de tesis sintético: 2000/2001 caracteres, 20/21 ítems, documento de más de 16000 y confirmación omitida o falsa.

## Procedimiento y comando

PUT de contexto en un proyecto de tesis sintético con los límites del contrato.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/2.2/ejecutar.py
```

## Resultado esperado

El límite válido se guarda; los casos que exceden límites o carecen de confirmación devuelven 422 sin cambiar la revisión guardada.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El límite válido se guardó y los cinco casos inválidos devolvieron 422 sin cambiar la revisión 1.

- ✔ El límite válido se guarda
- ✔ 2001 caracteres: 422
- ✔ 21 ítems: 422
- ✔ documento de más de 16000: 422
- ✔ confirmación omitida: 422
- ✔ confirmación falsa: 422
- ✔ La revisión guardada no cambia

[resultado.json](resultado.json) · [consola.txt](consola.txt)
