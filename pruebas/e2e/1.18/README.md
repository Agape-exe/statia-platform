# 1.18 Cerrar sesión y retomar una conversación

## Objetivo y trazabilidad

Tipo e2e · área Acceso · severidad 1.

Acceso. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Reingreso manual sin grabación.

## Escenario y entradas

Cuenta principal y conversación de prueba renombrada. Cerrar sesión, abrir su enlace directo y entrar de nuevo en el navegador Selenium.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear un proyecto sintético y renombrar su conversación. Cerrar sesión. Abrir el enlace directo y comprobar la redirección al acceso. Pausar el video para el reingreso manual. Abrir el mismo enlace y comprobar el título y mensajes. Eliminar y comprobar la ausencia del proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/1.18/ejecutar.py
```

## Resultado esperado

El enlace privado queda protegido tras salir y la conversación con su título vuelve a estar disponible al entrar de nuevo.

## Riesgo y limpieza

Riesgo de ejecución bajo. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**PASE** · Selenium: 2/2 comprobaciones cumplidas.

- ✔ El enlace privado queda protegido tras salir
- ✔ Al entrar de nuevo, la conversación vuelve con su título y mensajes

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 53.8 s. Video: 7.9 s, 0.20 MB. Turnos enviados al proveedor: 0. Intervención manual: Inicia sesión personalmente con la cuenta principal de pruebas. Deja esta misma pestaña abierta.. Limpieza: Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
