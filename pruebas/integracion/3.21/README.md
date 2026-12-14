# 3.21 Objeto privado en Supabase Storage

## Objetivo y trazabilidad

Tipo integracion · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/3.21).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Subir un dataset sintético desde Statia local. Leer el objeto exacto con la propietaria, una cuenta ajena y desde la ruta pública. Limpiar solo los objetos de esta ejecución.

## Procedimiento y comando

Descargar el original con la propietaria, con otra cuenta y sin sesión, y confirmar su eliminación.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/3.21/ejecutar.py
```

## Resultado esperado

La propietaria recibe contenido idéntico al original y la lectura ajena y pública se deniegan. La API confirma la eliminación de los objetos creados.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**FALLA** · Incumplido: La API confirma la eliminación y el objeto deja de leerse. Solo la propietaria leyó el original; ajena, anónima y ruta pública se denegaron y la eliminación se confirmó. Análisis posterior con una sonda aparte y datos ficticios: tras el DELETE el listado de Storage quedó en 0 y una URL nueva respondió 400; la URL ya leída devolvió la copia en caché (cf-cache-status HIT) y a los 90 s respondió 400. El objeto se borra, pero quien lo había leído con esa sesión puede recibir la copia durante un tiempo corto. En el estado intermedio la descarga por la API respondió 502.

- ✔ API con la propietaria: contenido idéntico
- ✔ API con la cuenta ajena: denegado sin contenido
- ✔ API sin sesión: denegado sin contenido
- ✔ Storage con la propietaria: contenido idéntico
- ✔ Storage con la cuenta ajena: denegado sin contenido
- ✔ Storage por la ruta pública: denegado sin contenido
- ✘ La API confirma la eliminación y el objeto deja de leerse

[resultado.json](resultado.json) · [consola.txt](consola.txt)
