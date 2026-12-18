# 1.4 Registro, confirmación y primer ingreso

## Objetivo y trazabilidad

Tipo e2e · área Acceso · severidad 2.

Acceso. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Alta/confirmación/acceso realizados por la propietaria, sin grabación de credenciales.

## Escenario y entradas

Navegador, cuenta autorizada nueva y acceso del titular al enlace de confirmación.

## Procedimiento y comando

Selenium contra https://app.statia.me. Abrir Registro desde una sesión cerrada. Pausar grabación mientras la propietaria completa y envía el formulario. Comprobar y grabar el aviso de confirmación. Pausar para que la propietaria abra el enlace recibido e inicie sesión con la cuenta nueva. Comprobar el panel vacío. Restaurar la sesión principal. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/1.4/ejecutar.py --omitir-alta
```

## Resultado esperado

El alta avisa que confirme el correo y el titular verifica la cuenta; las credenciales permiten entrar después.

## Riesgo y limpieza

Riesgo de ejecución medio. Cuenta nueva autorizada sin proyectos. Se restaura la sesión principal.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Alta, confirmación por correo y primer ingreso de una cuenta nueva omitidos a petición de la propietaria.

- — El registro avisa que hay que confirmar el correo
- — La titular confirma la cuenta desde el enlace recibido
- — Puede iniciar sesión y abrir el panel de proyectos

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 56.2 s. Video: 2.2 s, 0.02 MB. Turnos enviados al proveedor: 0. Intervención manual: Restaura la sesión principal para los casos restantes y deja esta pestaña abierta.. Limpieza: No se creó una cuenta ni un proyecto en este recorrido.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
