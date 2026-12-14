# 1.1 Equivalencias de inicio de sesión

## Objetivo y trazabilidad

Tipo caja-negra · área Acceso · severidad 2.

Acceso. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/1.1).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Navegador sin sesión. Correo vacío e inválido, contraseña vacía y credencial incorrecta de la cuenta autorizada.

## Procedimiento y comando

Enviar el acceso con correo vacío, correo inválido y contraseña vacía; después la propietaria escribe a mano una contraseña incorrecta, una sola vez.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/1.1/ejecutar.py
```

## Resultado esperado

Validación en español, sin solicitud remota para entradas inválidas; Supabase rechaza la contraseña incorrecta sin abrir sesión.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
