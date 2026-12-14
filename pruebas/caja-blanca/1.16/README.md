# 1.16 Ramas de validación de sesión

## Objetivo y trazabilidad

Tipo caja-blanca · área Acceso · severidad 1.

Acceso. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/1.16).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir app/core/auth.py con cobertura de ramas. Comparar una selección base con ramas de configuración ausente, red y cierre de sesión con un doble.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/1.16/ejecutar.py
```

## Resultado esperado

Coverage.py registra líneas y ramas por separado. Los casos añadidos pasan.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · core/auth.py: líneas 30/33, ramas 4/6 (66.7%); base 17 líneas y 1 ramas.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
