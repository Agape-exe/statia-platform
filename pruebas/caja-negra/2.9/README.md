# 2.9 Límite de 120 caracteres en nombre

## Objetivo y trazabilidad

Tipo caja-negra · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/2.9).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Escribir 119, 120 y 121 caracteres en el nombre y observar la solicitud de alta de la web publicada.

## Procedimiento y comando

Escribir 119, 120 y 121 caracteres; guardar solo el valor válido.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/2.9/ejecutar.py
```

## Resultado esperado

Admite 120, impide ingresar el carácter 121 y envía 120 en la solicitud de alta.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El campo aceptó 119 y 120 caracteres, ignoró el 121 y el alta real envió 120 y respondió 201.

- ✔ El campo admite 119 y 120 caracteres
- ✔ El carácter 121 no se puede ingresar
- ✔ La solicitud de alta envía un nombre de 120 caracteres

[resultado.json](resultado.json) · [consola.txt](consola.txt)
