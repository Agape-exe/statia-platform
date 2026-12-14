# 3.12 Ramas de extracción de instrumentos

## Objetivo y trazabilidad

Tipo caja-blanca · área Ingesta e instrumentos · severidad 2.

Ingesta e instrumentos. Condiciones, rutas de error y flujos internos. Mantenibilidad y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-blanca/3.12).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Medir app/services/instruments.py con extracción Word/PDF de la suite. Añadir diagnóstico para un error forzado del extractor PDF y lectura de etiquetas en un libro sintético.

## Procedimiento y comando

Coverage.py con ramas: selección base y ampliada.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-blanca/3.12/ejecutar.py
```

## Resultado esperado

Se informan líneas y ramas del extractor. El error se traduce a 422 y el libro conserva la pregunta.

## Riesgo y limpieza

Riesgo de ejecución bajo. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · services/instruments.py: líneas 199/217, ramas 88/106 (83.0%); base 162 líneas y 72 ramas.

- ✔ Las pruebas seleccionadas y Coverage terminan con salida 0
- ✔ Todos los módulos tienen medición de líneas y ramas

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/cobertura.json](evidencia/cobertura.json)
