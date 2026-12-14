# 3.4 Adjuntar instrumento y dataset

## Objetivo y trazabilidad

Tipo funcional · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/3.4).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

En una conversación de tesis, adjuntar instrumento y CSV de prueba desde el clip, sin envío al proveedor durante este caso.

## Procedimiento y comando

Adjuntar instrumento y CSV sintéticos desde el clip sin enviar mensaje.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/3.4/ejecutar.py
```

## Resultado esperado

Ambos archivos se asocian, quedan listos y aparecen con sus roles; el dataset está disponible en Datos.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**NO EJECUTADO** · Sin ejecución en esta campaña.


[resultado.json](resultado.json) · [consola.txt](consola.txt)
