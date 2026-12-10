# Generación de entregables de pruebas de Statia

`generar.ps1` produce la matriz Excel, los seis informes en Word y PDF y `resumen_resultados.md`. Usa las fichas y evidencias de `pruebas/` y funciona sin abrir una sesión en Statia ni llamar a servicios externos. Las referencias del ciclo anterior se usaron para definir el formato de las salidas.

## Repetir la generación

Requiere Windows con Word y Excel de escritorio, y el directorio `dependencies` del runtime de artefactos de Codex. El runtime aporta Python, Node.js, `python-docx`, Pillow, `openpyxl`, `pypdf` y `@oai/artifact-tool`. Desde la raíz, en PowerShell:

```powershell
.\pruebas\documentos\generar.ps1 `
  -Dependencias 'C:\ruta\al\runtime\dependencies' `
  -Carpeta 'C:\ruta\a\EntregablesTaller'
```

El script construye los archivos en una carpeta temporal, abre los editables con Office y coteja estados, IDs, capturas, anexos y totales antes de copiar los entregables. `-SoloEditables` omite la exportación a PDF y la verificación con Office. `-VistasExcel <carpeta>` guarda previsualizaciones opcionales de las primeras filas de cada hoja. Para revisar los resultados ya publicados, ejecutar `verificar.py` con Python del runtime y la carpeta de entrega.

## Incorporar fichas después de ampliar la matriz

1. Añadir el caso al final de `pruebas/matriz.json` con el siguiente ID de su área. Crear `pruebas/<tipo>/<id>/README.md` y `resultado.json`. Mantener los títulos de sección de una ficha existente y el mismo estado en el README y el JSON.
2. Registrar el escenario, entradas, salida esperada, resultado real y procedimiento. Se admiten varios pasos en una lista o en párrafos separados. Incorporar en `resultado.json` la salida de consola y las capturas enmascaradas verificadas. Las imágenes se leen de la carpeta de la ficha.
3. Actualizar `CUENTAS` o `SIN_SESION` en `fuentes.py` cuando un caso nuevo use cuenta de pruebas o navegación anónima. Los demás casos se presentan sin login aplicable.
4. Ejecutar el generador, comprobar la nueva distribución y revisar los perfiles de alcance de `informes.py` si cambió el método de un tipo.

El número `CP-x.y` sigue el orden de la matriz dentro de cada área. Los comentarios de ambas hojas incluyen el tipo, un resultado breve y la ruta de las evidencias. Las notas de Excel enlazan la ficha por su ruta. Word y PDF conservan su anexo de trazabilidad. El estado oficial se conserva en la fuente y el Excel aplica el vocabulario del modelo como equivalencia de presentación. El resumen lee la cantidad real de turnos del registro y muestra el tope acumulado de 27.

## Generar los manuales

Ejecuta `manuales.py <carpeta de entrega> --capturas <carpeta de PNG locales>` con el Python del runtime. Usa `acceso.png`, `registro.png`, `sesion-cerrada.png` y `proyectos.png` para incorporar capturas nuevas. Si faltan, el generador usa las evidencias enmascaradas de las fichas. Las figuras del chat, Datos, corrección y Resultados ya tienen evidencia local. El anexo de despliegue indica qué capturas de los paneles externos se deben aportar.

Exporta los dos manuales con `exportar_office.ps1 -Carpeta <carpeta de entrega> -Manuales`. Cuando cambie su contenido, comprueba el índice contra la paginación exportada y revisa los pies y capturas en ambos formatos.
