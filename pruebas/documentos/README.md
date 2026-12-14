# Generación de entregables de pruebas de Statia

Los generadores usan las fichas y evidencias de `pruebas/` y funcionan sin abrir una sesión en Statia ni llamar a servicios externos. Las referencias de ChemicalLab definen el formato de los informes.

> Estos generadores leen el formato de la campaña anterior. Hasta adaptarlos en la sesión 3, ejecútalos desde la revisión `108606e`.

## Repetir la generación

### Informes con fichas ilustradas

`informes_detallados.py` genera nueve informes en Word. Los códigos siguientes seleccionan los documentos durante la generación, exportación y verificación.

| Código | Nombre del archivo, sin extensión | Casos |
| --- | --- | ---: |
| `HU` | Pruebas de Humo Statia | 8 |
| `E2E` | Pruebas E2E Statia | 8 |
| `FU` | Pruebas Funcionales Statia | 16 |
| `UN` | Pruebas Unitarias Statia | 12 |
| `CB` | Pruebas de Caja blanca Statia | 10 |
| `CN` | Pruebas de Caja negra Statia | 18 |
| `CA` | Pruebas de Carga Statia | 6 |
| `IN` | Pruebas de Integración Statia | 10 |
| `AG` | Pruebas de Agentes (Terra) Statia | 8 |

Los ID históricos se conservan. Unitarias y Caja blanca comparten el prefijo de caso `UB`. E2E y Funcionales comparten `EF`. Integración y Agentes comparten `IT`. Cada informe empieza su propia numeración de evidencias. Si una ficha tiene varias capturas o extractos, se reúnen en una sola figura con todos los archivos citados en el pie. Word actualiza el índice y la paginación durante la exportación.

Desde la raíz, define `$python` con el ejecutable de Python del runtime. Usa una carpeta local de revisión fuera del repositorio.

```powershell
$trabajo = Join-Path $env:TEMP 'statia-informes'
$salida = Join-Path $trabajo 'entrega'
$imagenes = Join-Path $trabajo 'evidencias'
& $python pruebas/documentos/informes_detallados.py $salida --imagenes $imagenes --preparar-imagenes
```

Revisa visualmente todos los PNG antes de continuar. Se priorizan las capturas de la ficha. Para los casos con salida de consola se ilustran líneas del registro original, con el título y el estado como rótulo. Conserva en `$imagenes` solo las versiones revisadas y enmascara allí cualquier dato privado antes de generar los documentos.

```powershell
& $python pruebas/documentos/informes_detallados.py $salida --imagenes $imagenes
.\pruebas\documentos\exportar_office.ps1 -Carpeta $salida -Informes HU,E2E,FU,UN,CB,CN,CA,IN,AG
& $python pruebas/documentos/actualizar_excel.py $libroAprobado (Join-Path $salida 'casos de prueba.xlsx')
& $python pruebas/documentos/verificar.py $salida
```

Define `$libroAprobado` con la ruta del Excel vigente. El actualizador conserva la estructura, los estilos, los ID y las filas de grupo de SevenToy. Modifica las celdas de estado, resultados, comentarios de evidencia y totales que difieran. Con `-Informes`, la exportación abre únicamente los Word seleccionados. El verificador coteja las dos tablas de cada caso, las imágenes, las métricas de carga, las trazas de Terra, las páginas del índice, los estados del Excel y el total del resumen con la matriz. Renderiza los PDF y revisa márgenes, figuras y pies antes de publicar. Conserva los originales del destino en `anteriores` con el siguiente sufijo de versión disponible antes de sustituirlos.

Completa `casos_informes.json` por ID de `matriz.json` con objetivo, rol, entorno, precondiciones, entradas y pasos observables. Usa `incidencias` para un estado distinto de PASE, `figuras` para elegir las evidencias adjuntas, `recorte` o `recortes` con coordenadas relativas y `consolas` para elegir registros cuando la ficha carezca de capturas. `mediciones_informes.py` usa las consolas de carga y coteja los turnos de las trazas de agentes con `pruebas/turnos.jsonl`.

Todos los informes usan las diez filas del modelo de Humo, títulos azules, evidencias numeradas e índice paginado. Carga conserva el papel A4 y las tablas por escenario y muestra tiempos y RSS de los registros de Statia. Agentes incluye una tabla de turnos, herramientas y resultados por conversación.

### Generación integral de la primera versión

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

El número `CP-x.y` sigue el orden de la matriz dentro de cada área. Los comentarios de ambas hojas incluyen el tipo, un resultado breve y la ruta de las evidencias. Las notas de Excel enlazan la ficha por su ruta. Word y PDF conservan su anexo de trazabilidad. El índice en `pruebas/README.md` y el resultado de cada ficha registran el estado del caso planificado en `matriz.json`. Excel aplica el vocabulario del modelo. El resumen cuenta las entradas de `turnos.jsonl` y usa el límite de 29 turnos de la repetición.

## Generar los manuales

Ejecuta `manuales.py <carpeta de entrega> --capturas <carpeta de PNG locales>` con el Python del runtime. Usa `acceso.png`, `registro.png`, `sesion-cerrada.png` y `proyectos.png` para incorporar capturas nuevas. Si faltan, el generador usa las evidencias enmascaradas de las fichas. Las figuras del chat, Datos, corrección y Resultados ya tienen evidencia local. El anexo de despliegue indica qué capturas de los paneles externos se deben aportar.

Exporta los dos manuales con `exportar_office.ps1 -Carpeta <carpeta de entrega> -Manuales`. Cuando cambie su contenido, comprueba el índice contra la paginación exportada y revisa los pies y capturas en ambos formatos.
