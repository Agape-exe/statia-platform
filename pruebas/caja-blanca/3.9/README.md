# 3.9 Ramas de formatos estadísticos

## Objetivo y trazabilidad

Tipo caja-blanca · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/3.9).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir formats.py y statfiles.py con SAV/DTA de los fixtures, selección por extensión, variantes rechazadas y conversión de valores.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/3.9/ejecutar.py
```

## Resultado esperado

Coverage.py informa líneas y ramas por archivo. Las pruebas adicionales pasan.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · services/formats.py: líneas 19/19, ramas 2/2 (100.0%); base 18 líneas y 1 ramas. services/statfiles.py: líneas 82/87, ramas 28/36 (77.8%); base 77 líneas y 26 ramas.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
