# 3 Suite de backend

## Objetivo y trazabilidad

Tipo unitaria · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. Funciones y componentes aislados. Corrección y mantenibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/unitaria/3).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Suite completa de backend/tests en GitHub Actions (Linux), un proceso de pytest por módulo, sobre el commit de la campaña.

## Procedimiento y comando

Lee el job de backend de GitHub Actions del commit publicado en la PR.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/3/ejecutar.py
```

## Resultado esperado

Todos los módulos terminan sin fallos ni errores y se declara el recuento y las omisiones.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
