# Entregables de pruebas de Statia

Los generadores leen las fichas y la evidencia de `pruebas/` (`matriz.json`, `README.md`, `resultado.json` y `consola.txt` de cada caso). No abren sesión en Statia, no llaman a servicios externos y no cambian ningún estado.

| Archivo | Produce |
| --- | --- |
| `fuentes.py` | Lectura común de los casos: estados, campaña y revisión de cada resultado, identificadores `CP-x.y`, capturas asignadas (`FIGURAS`) y control de datos privados |
| `textos.py` | Textos redactados a mano: objetivos, hallazgos corregidos (`CORREGIDOS`), salvedades (`SALVEDADES`), observaciones, caja negra y perfil de cada informe |
| `consolas.py` | Imagen de consola de cada caso a partir de su `consola.txt`, sin cambiar el texto; las líneas omitidas se indican en la imagen |
| `informes.py` | Nueve informes en Word y `resumen_resultados.md` |
| `exportar_office.ps1` | PDF con índice y paginación actualizados (Word de escritorio) |
| `actualizar_excel.py` | `casos de prueba.xlsx` sobre la plantilla del curso |
| `grafico.py` y `capstone.py` | Resumen de pruebas del Informe Capstone, sin regenerar el resto |
| `verificar.py` | Coteja cifras y estados de todo lo anterior y busca correos, claves o tokens |
| `manuales.py` | Manuales de usuario y de despliegue |

| Código | Informe | Casos |
| --- | --- | ---: |
| `HU` | Pruebas de Humo Statia | 9 |
| `E2E` | Pruebas E2E Statia | 9 |
| `FU` | Pruebas Funcionales Statia | 17 |
| `UN` | Pruebas Unitarias Statia | 13 |
| `CB` | Pruebas de Caja blanca Statia | 11 |
| `CN` | Pruebas de Caja negra Statia | 19 |
| `CA` | Pruebas de Carga Statia | 6 |
| `IN` | Pruebas de Integración Statia | 12 |
| `AG` | Pruebas de Agentes (Terra) Statia | 8 |

## Repetir la generación

Requiere Python con `python-docx`, `openpyxl` y Pillow (`$python`), el entorno del backend para el gráfico y Word de escritorio. Antes de sustituir nada, copia los entregables vigentes a una subcarpeta de `anteriores`. `capstone.py` parte siempre de esa copia: no puede aplicarse dos veces al mismo informe.

```powershell
$entrega = 'C:\ruta\a\EntregablesTaller'
$anterior = Join-Path $entrega 'anteriores\<copia>'
$trabajo = Join-Path $env:TEMP 'statia-entrega'
$capturas = Join-Path $entrega 'capturas-nuevas'
```

```powershell
& $python pruebas/documentos/informes.py $trabajo --capturas $capturas
```

```powershell
.\pruebas\documentos\exportar_office.ps1 -Carpeta $trabajo -Informes HU,E2E,FU,UN,CB,CN,CA,IN,AG
```

```powershell
& $python pruebas/documentos/actualizar_excel.py (Join-Path $anterior 'casos de prueba.xlsx') (Join-Path $trabajo 'casos de prueba.xlsx')
```

```powershell
backend/.venv/Scripts/python.exe pruebas/documentos/grafico.py (Join-Path $trabajo 'grafico.png')
```

```powershell
& $python pruebas/documentos/capstone.py (Join-Path $anterior 'Informe Capstone Statia.docx') (Join-Path $trabajo 'Informe Capstone Statia.docx') (Join-Path $trabajo 'grafico.png') --capturas $capturas
```

```powershell
.\pruebas\documentos\exportar_office.ps1 -Carpeta $trabajo -Capstone
```

`-Capstone` actualiza solo la numeración de tablas y figuras y los índices. Con `-Informes CA` se rehace un solo informe, igual que con `informes.py … --informes CA`. Copia el resultado a `$entrega` y comprueba:

```powershell
& $python pruebas/documentos/verificar.py $entrega
```

### Campaña Selenium E2E

Primero registra los recorridos con `pruebas/e2e/<id>/ejecutar.py` y confirma los MP4 revisados en Git. Los cinco casos con OpenAI requieren `--autorizo-openai`. El perfil persiste fuera del repositorio y las credenciales se introducen personalmente durante las pausas de autenticación.

```powershell
& $python pruebas/documentos/informes.py $trabajo --capturas $capturas --informes E2E --sha-videos <sha-completo>
.\pruebas\documentos\exportar_office.ps1 -Carpeta $trabajo -Informes E2E
& $python pruebas/documentos/actualizar_excel.py (Join-Path $entrega 'casos de prueba.xlsx') (Join-Path $trabajo 'casos de prueba.xlsx') --solo-e2e
```

La opción `--solo-e2e` del generador de Excel actualiza las celdas de las fichas E2E en su ubicación original. La opción del verificador comprueba los informes y Excel con los resultados actuales; la comprobación completa informa si el Capstone o el resumen siguen reflejando el corte histórico.

Revisa los PDF página por página: el verificador no ve cortes, páginas en blanco ni datos dentro de una imagen.

## Capturas

No se toman capturas al generar. Se leen de la carpeta `--capturas`, fuera del repositorio, y deben llegar con los correos ya tapados. `FIGURAS`, en `fuentes.py`, asigna cada archivo a su caso e indica si se tomó al comprobarlo o después; en el segundo caso la fuente dice que solo ilustra la pantalla. Ninguna cambia el estado de un caso: la evidencia es siempre la consola. Si falta un archivo, la generación se detiene.

## Ampliar la matriz

1. Añadir el caso a `matriz.json` y su carpeta con `README.md`, `resultado.json` y `consola.txt`.
2. Añadir su objetivo en `textos.py`; si es de caja negra, también su ficha; si se corrigió y se repitió, su entrada en `CORREGIDOS`.
3. Declarar en `fuentes.py` si usa sesión anónima o dos cuentas.
4. Regenerar y ajustar las cifras de esta tabla. `capstone.py` sustituye frases concretas del informe anterior y se detiene si no las encuentra.

## Manuales

`manuales.py <carpeta> --capturas <carpeta de PNG>` sigue leyendo capturas guardadas en las fichas de la campaña anterior; para regenerarlos, ejecútalo desde la revisión `108606e`.
