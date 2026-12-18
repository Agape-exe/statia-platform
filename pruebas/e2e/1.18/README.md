# 1.18 Cerrar sesión y retomar una conversación

## Objetivo y trazabilidad

Tipo e2e · área Acceso · severidad 1.

Acceso. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Reingreso manual sin grabación.

## Escenario y entradas

Cuenta principal y conversación de prueba renombrada. Cerrar sesión, abrir su enlace directo y entrar de nuevo en el navegador integrado.

## Procedimiento y comando

Selenium contra https://app.statia.me. Cerrar sesión, abrir el enlace de una conversación propia renombrada y volver a entrar a mano. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/1.18/ejecutar.py
```

## Resultado esperado

El enlace privado queda protegido tras salir y la conversación con su título vuelve a estar disponible al entrar de nuevo.

## Riesgo y limpieza

Riesgo de ejecución bajo. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**FALLA** · Selenium: 1/4 comprobaciones cumplidas. Causa: Cerrar sesión y abrir enlace privado: TypeError; Limpieza verificada; Grabación completa: RuntimeError La pestaña dejó de estar disponible durante la intervención manual; no se verificó el reingreso. El grabador inicial descartó el video parcial al perder el canal CDP.

- ✔ El enlace privado queda protegido tras salir
- ✘ Cerrar sesión y abrir enlace privado: TypeError
- ✘ Limpieza verificada
- ✘ Grabación completa: RuntimeError

[resultado.json](resultado.json) · [consola.txt](consola.txt)
