# 1.18 Cerrar sesión y retomar una conversación

## Objetivo y trazabilidad

Tipo e2e · área Acceso · severidad 1.

Acceso. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/1.18).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Cuenta principal y conversación de prueba renombrada. Cerrar sesión, abrir su enlace directo y entrar de nuevo en el navegador integrado.

## Procedimiento y comando

Cerrar sesión, abrir el enlace de una conversación propia renombrada y volver a entrar a mano.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/1.18/ejecutar.py
```

## Resultado esperado

El enlace privado queda protegido tras salir y la conversación con su título vuelve a estar disponible al entrar de nuevo.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Tras cerrar sesión, el enlace directo de la conversación redirigió a /login sin mostrar el título; después de que la propietaria entrara a mano, el mismo enlace abrió la conversación «QA 1.18 retomar» como activa, con sus mensajes.

- ✔ El enlace privado queda protegido tras salir
- ✔ Al entrar de nuevo, la conversación vuelve a estar disponible con su título

[resultado.json](resultado.json) · [consola.txt](consola.txt)
