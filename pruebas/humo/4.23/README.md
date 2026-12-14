# 4.23 Notebooks vacío y protegido

## Objetivo y trazabilidad

Tipo humo · área Datos y resultados · severidad 2.

Datos y resultados. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Caso nuevo de esta campaña.

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir Notebooks de un proyecto vacío con sesión y sin ella.

## Procedimiento y comando

Abrir Notebooks de un proyecto vacío con sesión y sin ella.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/4.23/ejecutar.py
```

## Resultado esperado

Con sesión muestra navegación y estado vacío. Sin sesión redirige al acceso y la API deniega. Cero turnos.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Con sesión se vieron la navegación del proyecto y «Aún no hay notebooks». La API respondió 200 con lista vacía y 401 sin credencial.

- ✔ Con sesión muestra navegación y estado vacío
- ✔ Sin sesión redirige al acceso
- ✔ La API deniega sin credencial
- ✔ No se gasta ningún turno

Comprobaciones adicionales

- ✔ La API autenticada devuelve 200 y una lista vacía
- ✔ Sin sesión, el navegador va a /login y la API devuelve 401

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/notebooks_vacio.jpg](evidencia/notebooks_vacio.jpg)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/humo/4.23/resultado.json).
