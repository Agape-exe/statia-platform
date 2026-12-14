# 4.3 Ingesta y consulta con datos grandes

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.3).

## Entorno y precondiciones

**local/CI.** Dependencias del repositorio instaladas; sin acceso a datos ni cuentas reales.

## Escenario y entradas

Ingesta real en subproceso con CSV sintéticos de 1.700, 6.300 y 200.000 filas y de 300, 500 y 1.000 columnas; aviso de Datos en jsdom.

## Procedimiento y comando

Procesos locales de ingesta y lectura con archivos sintéticos generados en una carpeta temporal.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.3/ejecutar.py
```

## Resultado esperado

Se registran tiempo y RSS. Los de 300 y 500 columnas generan perfil, última página y exploración. El de 1.000 conserva su original y queda sin vista previa. La interfaz explica el aviso.

## Riesgo y limpieza

Riesgo de ejecución medio. Los archivos sintéticos viven en carpetas temporales que se eliminan al terminar.

## Resultado obtenido y evidencia

**PASE** · tesis-1700: 1.4 s, 129.9 MiB · tesis-6300: 1.6 s, 136.1 MiB · 25m: 9.8 s, 231.7 MiB · 300col: 3.9 s, 182.0 MiB · 500col: 9.9 s, 249.4 MiB · 1000col: 3.3 s, 98.0 MiB. Vitest: Test Files  1 passed (1) · Tests  5 passed (5)

- ✔ El script de medición termina con salida 0
- ✔ Se miden los seis escenarios
- ✔ tesis-1700: perfil, última página de 50 y exploración
- ✔ tesis-6300: perfil, última página de 50 y exploración
- ✔ 25m: perfil, última página de 50 y exploración
- ✔ 300col: perfil, última página de 50 y exploración
- ✔ 500col: perfil, última página de 50 y exploración
- ✔ 1000col: conserva el original y avisa en lugar de perfilar
- ✔ La interfaz de Datos pasa sus pruebas de avisos

[resultado.json](resultado.json) · [consola.txt](consola.txt)
