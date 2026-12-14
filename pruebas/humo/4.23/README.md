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

**PASE** · Con sesión, Notebooks de un proyecto vacío mostró los módulos y «Aún no hay notebooks»; sin sesión redirigió a /login y GET /notebooks sin credencial devolvió 401.

- ✔ Con sesión muestra navegación y estado vacío
- ✔ Sin sesión redirige al acceso
- ✔ La API deniega sin credencial
- ✔ No se gasta ningún turno

[resultado.json](resultado.json) · [consola.txt](consola.txt)
