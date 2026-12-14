# 2.8 Nombre de proyecto vacío o con espacios

## Objetivo y trazabilidad

Tipo caja-negra · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/2.8).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir la creación de proyecto general en Edge local. Probar nombre vacío y nombre formado solo por espacios.

## Procedimiento y comando

Probar el nombre vacío y de solo espacios en el alta.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/2.8/ejecutar.py
```

## Resultado esperado

Ambos muestran la validación de longitud y no se hace un alta.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
