# 4.6 Ramas de exportación de resultados

## Objetivo y trazabilidad

Tipo caja-blanca · área Datos y resultados · severidad 2.

Datos y resultados. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/4.6).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir chat_exports.py y analysis_exports.py. Añadir exportaciones de resultados sintéticos con p pequeño, nulos y Markdown escapado. Comprobar hashes para un resultado del motor histórico aislado.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/4.6/ejecutar.py
```

## Resultado esperado

Las pruebas de ZIP comprueban sus entradas. Coverage.py registra líneas y ramas por módulo.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · services/chat_exports.py: líneas 58/58, ramas 20/20 (100.0%); base 56 líneas y 18 ramas. services/analysis_exports.py: líneas 60/66, ramas 19/24 (79.2%); base 13 líneas y 2 ramas.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
