# Entregables de pruebas de Statia

Los generadores leen las fichas y la evidencia de `pruebas/` (`matriz.json`, `README.md`, `resultado.json` y `consola.txt` de cada caso). No abren sesión en Statia, no llaman a servicios externos y no cambian ningún estado.

| Archivo | Produce |
| --- | --- |
| `fuentes.py` | Lectura común de los casos: estados, identificadores `CP-x.y`, capturas asignadas y control de datos privados |
| `textos.py` | Textos redactados a mano: objetivos, causa e impacto de lo que no es PASE, caja negra y perfil de cada informe |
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
```

```powershell
& $python pruebas/documentos/informes.py $trabajo --manual (Join-Path $entrega 'Manual de usuario de Statia.docx')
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
& $python pruebas/documentos/capstone.py (Join-Path $anterior 'Informe Capstone Statia.docx') (Join-Path $trabajo 'Informe Capstone Statia.docx') (Join-Path $trabajo 'grafico.png')
```

Abre el Capstone generado en Word, actualiza campos e índices y expórtalo a PDF. Copia el resultado a `$entrega` y comprueba:

```powershell
& $python pruebas/documentos/verificar.py $entrega
```

Revisa los PDF página por página: el verificador no ve cortes, páginas en blanco ni datos dentro de una imagen.

## Capturas

No se toman capturas al generar. Los informes reutilizan las de la campaña anterior desde la revisión `108606e`, rotuladas con su fecha, y las del manual de usuario para Notebooks, rotuladas como tales. Ninguna cambia el estado de un caso. `TAPADOS`, en `informes.py`, cubre zonas sensibles de capturas antiguas.

## Ampliar la matriz

1. Añadir el caso a `matriz.json` y su carpeta con `README.md`, `resultado.json` y `consola.txt`.
2. Añadir su objetivo en `textos.py`; si es de caja negra, también su ficha; si no es PASE, causa e impacto.
3. Declarar en `fuentes.py` si usa sesión anónima o dos cuentas.
4. Regenerar y ajustar las cifras de esta tabla. `capstone.py` sustituye frases concretas del informe anterior y se detiene si no las encuentra.

## Manuales

`manuales.py <carpeta> --capturas <carpeta de PNG>` sigue leyendo capturas guardadas en las fichas de la campaña anterior; para regenerarlos, ejecútalo desde la revisión `108606e`.
