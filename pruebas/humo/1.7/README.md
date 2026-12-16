# 1.7 Pantalla de acceso desde Datos sin sesión

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir en el navegador integrado, sin sesión, la URL profunda de Datos de un ID sintético.

## Procedimiento y comando

Abrir /proyectos/<uuid sintético>/datos sin sesión.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/humo/1.7/ejecutar.py
```

## Resultado esperado

Redirige a /login y muestra título, campos, botón habilitado y enlace a registro.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · La URL profunda de Datos redirigió a /login. El título, los dos campos, el botón habilitado y el enlace a registro estaban visibles.

- ✔ La URL profunda de Datos redirige a /login
- ✔ Se muestran título, campo de correo y de contraseña
- ✔ El botón Iniciar sesión está habilitado
- ✔ Hay enlace a registro

[resultado.json](resultado.json) · [consola.txt](consola.txt)
