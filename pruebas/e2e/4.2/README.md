# 4.2 Chat, análisis y descarga de resultados

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para gastar turnos o correcciones.

## Escenario y entradas

Pedir en la web publicada descriptivos y un histograma sobre una columna con media conocida, abrir Resultados y descargar el ZIP.

## Procedimiento y comando

Guion canónico de descriptivos e histograma; Resultados y ZIP.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.2/ejecutar.py
```

## Resultado esperado

La respuesta incluye tabla respaldada, media esperada e histograma. Resultados recupera el registro de la conversación y el ZIP contiene CSV, PNG y resumen.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · En el chat publicado, con la sesión de la propietaria, se ve el histograma de puntajes (10 a 40).

- ✔ La respuesta incluye una tabla respaldada
- ✔ La media es la esperada (25 con 4 observaciones)
- ✔ Se muestra el histograma
- ✔ Resultados recupera el registro de la conversación
- ✔ El ZIP contiene CSV, PNG y resumen

Comprobaciones adicionales

- ✔ El chat referencia un histograma servido como PNG
- ✔ El ZIP contiene CSV con datos, PNG y resumen concordante

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/histograma_chat.jpg](evidencia/histograma_chat.jpg)
