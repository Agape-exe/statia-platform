# 2.10 Límite de 2.000 caracteres en descripción

## Objetivo y trazabilidad

Tipo caja-negra · área Proyectos y contexto · severidad 2.

Proyectos y contexto. Equivalencias, límites, archivos válidos e inválidos y contratos visibles. Corrección y tolerancia a errores.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/caja-negra/2.10).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Escribir 1.999, 2.000 y 2.001 caracteres en la descripción y observar la solicitud de alta de la web publicada.

## Procedimiento y comando

Escribir 1.999, 2.000 y 2.001 caracteres; guardar solo el valor válido.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/caja-negra/2.10/ejecutar.py
```

## Resultado esperado

Admite 2.000, impide ingresar el carácter 2.001 y envía 2.000 en la solicitud de alta.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El campo aceptó 1.999 y 2.000 caracteres, ignoró el 2.001 y el alta real envió 2.000 y respondió 201.

- ✔ El campo admite 1.999 y 2.000 caracteres
- ✔ El carácter 2.001 no se puede ingresar
- ✔ La solicitud de alta envía una descripción de 2.000 caracteres

[resultado.json](resultado.json) · [consola.txt](consola.txt)
