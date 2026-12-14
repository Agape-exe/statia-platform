# 4.11 Corregir dataset con formatos no admitidos

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 2.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.11).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

En Edge local, seleccionar DOC y ODS sintéticos de Formatos. Ambas solicitudes usan un servidor de prueba sin salida a OpenAI.

## Procedimiento y comando

Elegir DOC y ODS sintéticos en Corregir dataset.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.11/ejecutar.py
```

## Resultado esperado

La API rechaza ambos formatos con indicación de formatos admitidos, no abre revisión y el original se conserva.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · En Corregir dataset, DOC mostró «El formato Word antiguo .doc no se interpreta. Convierte el documento a DOCX o PDF.» y ODS «El formato ODS no se admite. Ábrelo y guárdalo como XLSX.»; no se abrió revisión (job nulo) y no hubo envío a OpenAI, porque el rechazo ocurre por la extensión antes de crear el trabajo. Los archivos ficticios solo existían en la página. Se ejecutó contra el despliegue, no contra un servidor de prueba.

- ✔ DOC se rechaza indicando a qué formato convertirlo
- ✔ ODS se rechaza indicando a qué formato convertirlo
- ✔ No se abre ninguna revisión
- ✔ El original se conserva

[resultado.json](resultado.json) · [consola.txt](consola.txt)
