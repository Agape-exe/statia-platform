# 1.7 Pantalla de acceso desde Datos sin sesión

## Objetivo y trazabilidad

Tipo humo · área Acceso · severidad 1.

Acceso. Arranque, salud, origen del frontend, rutas protegidas y navegación inicial. Disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/humo/1.7).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir una URL profunda de Datos con un ID sintético en Edge, con un contexto de navegador sin sesión.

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

**PASE** · La URL profunda de Datos sin sesión terminó en /login con título, dos campos, botón habilitado y enlace a registro.

- ✔ La URL profunda de Datos redirige a /login
- ✔ Se muestran título, campo de correo y de contraseña
- ✔ El botón Iniciar sesión está habilitado
- ✔ Hay enlace a registro

[resultado.json](resultado.json) · [consola.txt](consola.txt)
