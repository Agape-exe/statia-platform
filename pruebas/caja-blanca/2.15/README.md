# 2.15 Ramas de contexto de investigación

## Objetivo y trazabilidad

Tipo caja-blanca · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/2.15).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir API, modelo y servicio de contexto. Recorrer las salidas para proyectos generales, sin contexto, con revisión válida y con revisión rechazada.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/2.15/ejecutar.py
```

## Resultado esperado

Se informan líneas y ramas por archivo, con las pruebas adicionales ejecutadas.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · api/research_context.py: líneas 27/28, ramas 5/6 (83.3%); base 27 líneas y 5 ramas. models/research_context.py: líneas 42/42, ramas 6/6 (100.0%); base 42 líneas y 6 ramas. services/research_context.py: líneas 18/18, ramas 6/6 (100.0%); base 17 líneas y 5 ramas.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
