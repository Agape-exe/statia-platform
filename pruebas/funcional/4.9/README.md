# 4.9 Descarga original de un instrumento Excel

- **Tipo** · funcional
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Adjuntar un XLSForm sintético como instrumento desde una conversación de tesis y descargarlo en Datos.

## Salida esperada

El instrumento aparece con su rol y la descarga Excel coincide byte a byte con el original.

## Resultado y estado final

**PASE** · Datos mostró el rol Instrumento y devolvió un XLS de 9728 bytes idéntico al original.

[consola.txt](consola.txt) · [descarga-instrumento.png](descarga-instrumento.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

## Limpieza de Storage

Storage listado y vinculado a la subida de esta ejecución antes de borrar: [propietaria]/3e7513a4-7b27-4bc1-9037-752a30055697/3259af16-0526-478a-9c8b-1e2cc3c689eb/xlsform_kobo.xls. DELETE 200, listado posterior vacío y GET directo [400].
