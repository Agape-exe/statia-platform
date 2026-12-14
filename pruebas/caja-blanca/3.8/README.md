# 3.8 Ramas de lectura de CSV

## Objetivo y trazabilidad

Tipo caja-blanca · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/3.8).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir app/services/text_tables.py en el lector real con Coverage.py y seguimiento del subproceso. Añadir UTF-16 sin BOM, Latin-1 y muestra parcial.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/3.8/ejecutar.py
```

## Resultado esperado

Se informan líneas y ramas del lector. Las nuevas entradas pasan.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · services/text_tables.py: líneas 163/296, ramas 54/132 (40.9%); base 145 líneas y 47 ramas.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
