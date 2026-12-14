# 3.21 Objeto privado en Supabase Storage

## Objetivo y trazabilidad

Tipo integracion · área Ingesta e instrumentos · severidad 1.

Ingesta e instrumentos. React, FastAPI, Supabase y Terra. Interoperabilidad, integridad y confidencialidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/integracion/3.21).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; sesión de la campaña en un archivo temporal fuera del repositorio cuando el caso la requiere.

## Escenario y entradas

Subir un dataset sintético por la API publicada. Leer el objeto exacto con la propietaria, una cuenta ajena, sin sesión y por la ruta pública, y después eliminarlo.

## Procedimiento y comando

Descargar el original con la propietaria, con otra cuenta y sin sesión, y confirmar su eliminación.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/integracion/3.21/ejecutar.py
```

## Resultado esperado

La propietaria recibe contenido idéntico al original y la lectura ajena y pública se deniegan. La API confirma la eliminación de los objetos creados.

**Ajuste autorizado para C2.** «La API confirma la eliminación y el objeto deja de leerse» se comprueba con la descarga de FastAPI en 404 y una petición autenticada nueva a Storage sin reutilizar la caché. Se conserva como diagnóstico la respuesta de la misma URL ya consultada. Supabase documenta que su CDN puede servir una respuesta anterior sin volver a comprobar el acceso. El ajuste distingue esa copia del estado del objeto en Storage. [Documentación de Supabase](https://supabase.com/kb/troubleshooting/storage-private-bucket-files-still-accessible-after-remove-access-or-logout)

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**FALLA** · Incumplido: La API confirma la eliminación y el objeto deja de leerse. Storage respondió 200 al pedir la misma URL después del borrado; la API respondió 404.

- ✔ API con la propietaria: contenido idéntico
- ✔ API con la cuenta ajena: denegado sin contenido
- ✔ API sin sesión: denegado sin contenido
- ✔ Storage con la propietaria: contenido idéntico
- ✔ Storage con la cuenta ajena: denegado sin contenido
- ✔ Storage por la ruta pública: denegado sin contenido
- ✘ La API confirma la eliminación y el objeto deja de leerse

Comprobaciones adicionales

- ✔ La página de registros se pudo leer y repetir antes del borrado
- ✔ La página de registros ya leída responde 404 después del borrado

[resultado.json](resultado.json) · [consola.txt](consola.txt)

[Resultado de C1-2026-12-14](https://github.com/Agape-exe/statia-platform/tree/1a6fb500c12f12b7f1e8da13c695feea15723391/pruebas/integracion/3.21/resultado.json).
