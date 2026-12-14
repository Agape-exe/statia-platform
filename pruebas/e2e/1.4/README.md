# 1.4 Registro, confirmación y primer ingreso

## Objetivo y trazabilidad

Tipo e2e · área Acceso · severidad 2.

Acceso. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/e2e/1.4).

## Entorno y precondiciones

**despliegue.** La propietaria realiza el paso a mano.

## Escenario y entradas

Navegador, cuenta autorizada nueva y acceso del titular al enlace de confirmación.

## Procedimiento y comando

La propietaria hace a mano el alta, la confirmación por correo y el primer ingreso, cuando se le pida.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/1.4/ejecutar.py
```

## Resultado esperado

El alta avisa que confirme el correo y el titular verifica la cuenta; las credenciales permiten entrar después.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Prueba manual informada por la usuaria. Se mostró el aviso de confirmación; abrió el enlace recibido y pudo iniciar sesión. El panel mostró «Mis proyectos» sin proyectos. La usuaria volvió a introducir la dirección tras un error de escritura en el primer intento.


Comprobaciones adicionales

- ✔ El registro avisa que hay que confirmar el correo
- ✔ La titular confirma la cuenta desde el enlace recibido
- ✔ Puede iniciar sesión y abrir el panel de proyectos

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/e2e/1.4/resultado.json).
