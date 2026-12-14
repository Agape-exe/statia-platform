# 1.13 Sintaxis de correo y contraseña vacía

## Objetivo y trazabilidad

Tipo caja-negra · área Acceso · severidad 2.

Acceso. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/1.13).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Formulario de acceso publicado, sin sesión: arroba doble, dominio sin punto, espacio interno y correo válido con etiqueta pero contraseña vacía.

## Procedimiento y comando

Probar arroba doble, dominio sin punto, espacio interno y correo con etiqueta sin contraseña.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/1.13/ejecutar.py
```

## Resultado esperado

Validaciones locales en español. Cero solicitudes de autenticación.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Las tres sintaxis inválidas mostraron «Ingresa un correo electrónico válido.», la contraseña vacía «Ingresa tu contraseña.» y no hubo solicitudes a Auth.

- ✔ Arroba doble muestra la validación en español
- ✔ Dominio sin punto muestra la validación en español
- ✔ Espacio interno muestra la validación en español
- ✔ Correo con etiqueta y contraseña vacía pide la contraseña
- ✔ No sale ninguna solicitud de autenticación

[resultado.json](resultado.json) · [consola.txt](consola.txt)
