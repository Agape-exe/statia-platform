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

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
