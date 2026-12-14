# 4.4 Concurrencia HTTP sin OpenAI

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.4).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para cada escalón.

## Escenario y entradas

Treinta solicitudes al despliegue con diez concurrentes, a salud y a la lista de archivos sin credencial.

## Procedimiento y comando

Treinta solicitudes con diez concurrentes a la salud y a la lista de archivos sin credencial.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.4/ejecutar.py
```

## Resultado esperado

Códigos esperados 200 y 401; medir mediana, p95 y RSS de Uvicorn. No se aplica un SLA externo.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · 30 solicitudes con concurrencia 10: salud Counter({200: 15}), lista sin credencial Counter({401: 15}); mediana 219.0 ms, p95 453.0 ms. RSS máximo muestreado de Uvicorn: 93.6 MiB (30/30 solicitudes).

- ✔ Salud responde 200 y la lista sin credencial 401
- ✔ Se miden mediana y p95
- ✔ Se mide la memoria de Uvicorn

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/carga/4.4/resultado.json).
