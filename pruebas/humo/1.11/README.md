# 1.11 Presencia de la clave de OpenAI

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 2.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.11).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Leer la configuración de OpenAI del entorno local y registrar solo si hay un valor.

## Procedimiento y comando

Lee backend/.env y registra solo si OPENAI_API_KEY tiene valor. Sin llamadas.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.11/ejecutar.py
```

## Resultado esperado

La variable está configurada. No se imprime el valor ni se llama al proveedor.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · OPENAI_API_KEY configurada: sí. Solicitudes a OpenAI: 0.

- ✔ La variable tiene un valor

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/1.11/resultado.json).
