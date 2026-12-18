# 4.13 Corrección de un formato convertible y descarga XLSX

## Objetivo y trazabilidad

Tipo e2e · área Datos y resultados · severidad 1.

Datos y resultados. Recorridos completos, persistencia y recuperación tras recarga. Adecuación funcional y fiabilidad.

## Entorno y precondiciones

**despliegue.** Selenium 4, Edge o Chrome Chromium, ffmpeg y perfil preparado con preparar_perfil.py. Permiso explícito y --autorizo-openai.

## Escenario y entradas

Revisar un SAV sintético, elegir un cambio, descargar XLSX y comprobar la hoja Etiquetas y el original intacto. Diagnóstico y aplicación requieren dos turnos de corrección.

## Procedimiento y comando

Selenium contra https://app.statia.me. Crear proyecto temporal y abrir Corregir dataset. Adjuntar SAV sintético para diagnosticar. Solicitar únicamente el cambio de categoría de distrito. Descargar XLSX, cotejar datos y Etiquetas con el oráculo y comprobar la huella del original. Descartar revisión y eliminar proyecto. Esperas explícitas, aserciones y video CDP por caso.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/e2e/4.13/ejecutar.py --autorizo-openai
```

## Resultado esperado

Se descarga una copia XLSX con etiquetas y cambio explícito y el original queda intacto.

## Riesgo y limpieza

Riesgo de ejecución medio. Proyecto y archivos sintéticos eliminados al cierre; descargas temporales descartadas.

## Resultado obtenido y evidencia

**PASE** · Selenium: 4/4 comprobaciones cumplidas.

- ✔ Se descarga una copia XLSX con hojas Datos y Etiquetas
- ✔ Cambia solo lo pedido (23 celdas)
- ✔ La copia lleva las etiquetas y los perdidos declarados
- ✔ El original queda intacto

Selenium 4.39.0 · MicrosoftEdge 159.0.4402.55 · Python 3.12.10. Duración del recorrido: 49.3 s. Video: 29.2 s, 0.21 MB. Turnos enviados al proveedor: 2. Intervención manual: ninguna. Limpieza: Revisión descartada mediante Revisar otro archivo; el selector se mostró de nuevo. Proyecto sintético eliminado mediante la interfaz; no figura después de recargar.

[resultado.json](resultado.json) · [consola.txt](consola.txt) · [evidencia/recorrido.mp4](evidencia/recorrido.mp4)
