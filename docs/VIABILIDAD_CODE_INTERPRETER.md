# Viabilidad de Terra con Code Interpreter

Pruebas reales del 7 de diciembre de 2026 con `gpt-6.1-terra` (Responses API), esfuerzo de
razonamiento `low`, contenedores de 1 GB y **solo datos sintéticos**. Script:
`backend/scripts/check_code_interpreter.py`.

## Conclusión: viable con condiciones

Terra ejecuta Python, devuelve código, salidas, JSON y gráficos, y sus cifras coinciden con el
cálculo local. Las condiciones son tres:

1. **Controlar cómo se leen los Excel grandes.** Sin indicación, el modelo agota la memoria de 1 GB
   con un libro de 24,7 MB y el turno falla.
2. **Usar streaming** si el turno puede superar 150 s.
3. **Tratar el contenedor como temporal**: guardar lo necesario al terminar cada turno.

## Resultados

| Comprobación | Resultado |
| --- | --- |
| Herramienta `code_interpreter` en Terra | Admitida con contenedor automático y explícito de 1 GB |
| Subida directa de CSV y XLSX al contenedor | Funciona; los archivos no aparecen en la Files API |
| Nombre de los archivos subidos | Cambia: `/mnt/data/<prefijo>-datos.csv`. La ruta real viene en la respuesta de la subida |
| Código, salidas de consola, JSON y PNG | Recuperados. Las salidas requieren `include: ["code_interpreter_call.outputs"]` |
| Módulo `.py` propio | Importado y usado, pero con `importlib` y la ruta real: el prefijo impide un `import` normal |
| Segundo turno en el mismo contenedor | Conserva archivos y variables en memoria (4,3 s) |
| Contenedor borrado | Error 404 «Container … not found» |
| Recuperación tras el borrado | Contenedor nuevo, CSV subido otra vez y mismo historial: correcta (7,3 s) |
| Código que lanza una excepción | La llamada figura como `completed` y sin salidas: el error no aparece en `outputs` |

### Entorno

Python 3.13.5, 2 CPU, límite de memoria de 1 GiB y **sin acceso a red** (falla la resolución de nombres).

| Librería | Versión | Librería | Versión |
| --- | --- | --- | --- |
| pandas | 2.2.3 | scikit-learn | 1.8.0 |
| numpy | 2.3.5 | openpyxl | 3.1.5 |
| scipy | 1.17.0 | matplotlib | 3.10.8 |
| statsmodels | 0.14.6 | seaborn | 0.13.2 |

**No están**: pingouin, pyarrow, duckdb, polars, python-calamine ni factor-analyzer. Sin red no se
pueden instalar desde PyPI.

### Exactitud

120 casos sintéticos. La referencia local usa las fórmulas con la biblioteca estándar; SciPy solo
aporta la cola de la distribución t. El alfa se calculó con el módulo propio subido al contenedor.

| Medida | Code Interpreter | Diferencia con el cálculo local |
| --- | --- | --- |
| t de Welch | −3,815084 | 9 × 10⁻¹⁵ |
| Grados de libertad | 107,936639 | 3 × 10⁻¹⁴ |
| p | 0,000227242 | 8 × 10⁻¹⁸ |
| Alfa de Cronbach | 0,873129 | 1 × 10⁻¹⁶ |

Es un solo caso por prueba: acredita el entorno, no que el modelo elija siempre el método correcto.

### Excel multihoja en 1 GB

Los picos son los de un proceso aparte que solo lee el libro y calcula una media por hoja.

| Libro (4 hojas) | Lectura | Turno | Pico | Resultado |
| --- | --- | --- | --- | --- |
| 44 KB, 4 000 celdas | pandas, una a una / todas | 5,6 / 5,2 s | 68 / 69 MiB | Correcto |
| 24,7 MB, 2,64 M celdas | pandas, una a una / todas | 28,5 / 30,0 s | 127 / 205 MiB | Correcto |
| 24,7 MB, 2,64 M celdas | `openpyxl.load_workbook` completo | 26,3 s | — | **Proceso eliminado (código −9)** |
| 18,5 MB, 29,6 M celdas | pandas, una a una / todas | 198,9 / 207,8 s | 333 / 522 MiB | Correcto, supera 150 s |

El último libro roza el máximo de Statia (30 M de celdas por libro). Subir 25 MB tardó de 7 a 12 s.

**Pregunta abierta** sobre el libro de 24,7 MB («media y desviación de v0 en cada hoja»):

- Sin indicación de lectura: falló las **5 veces** con un error 400 genérico («There was an issue with
  your request»), en dos de ellas medido a los 66 y 166 s. El contenedor seguía como `running`. La API no
  dice la causa. Es compatible con falta de memoria: con el libro pequeño el modelo eligió
  `load_workbook` completo, y esa lectura muere con el grande.
- Con la instrucción «solo `pandas.read_excel`, una hoja cada vez»: correcta en 119 s (1 intento).
  Leyó el libro dos veces, así que el tiempo es mejorable.

### Latencia, tokens y costo

| Turno | Tiempo | Tokens de entrada / salida | Costo de tokens |
| --- | --- | --- | --- |
| Cálculo simple | 5,5 s | 1 258 / 34 | US$0,002 |
| Análisis completo (Welch, alfa, JSON y PNG) | 18,5 s | 3 757 / 574 | US$0,008 |
| Segundo turno | 4,3 s | 3 998 / 108 | US$0,004 |
| Pregunta abierta, libro de 24,7 MB | 119 s | 2 370 / 294 | US$0,004 |

El contenedor de 1 GB cuesta más que los tokens: US$0,03 por sesión de 20 minutos. La página de
precios menciona también cobro por minuto con un mínimo de 5; aquí se estimó siempre US$0,03.
Gasto estimado de la sesión: **US$0,68** de US$2. No incluye los tokens de los turnos que
terminaron en error 400, porque la API no los informa; no se contrastó con la facturación.

### Turnos de más de 150 s

Prueba con esperas de hasta 170 s dentro del contenedor:

| Modo | Termina | Salidas de consola |
| --- | --- | --- |
| Directo | Sí, 175 s | Sí |
| `background: true` y consulta periódica (`store` `false` o `true`) | Sí, 176 s con `false` | **No**: `outputs` llega vacío |
| `background: true` con `stream: true` | Sí (solo se probó un turno corto) | Sí, en `response.output_item.done` |

En segundo plano la API no admite `reasoning.encrypted_content` y conserva temporalmente la
respuesta aunque se envíe `store: false`. Se puede borrar con `DELETE /responses/{id}` (200).

## Decisiones para las sesiones 2 y 3

**Sesión 2, «Corregir dataset»**

- Las funciones verificadas van en un módulo propio y dependen solo de pandas, numpy, scipy y
  statsmodels.
- El resultado se guarda como archivo en `/mnt/data` y el servidor lo descarga y valida. No se toma
  del texto del modelo.
- Los originales siguen en Supabase; el contenedor trabaja con una copia.

**Sesión 3, chat**

- Contenedor explícito de 1 GB por conversación, creado al primer análisis. Con un 404, crear otro,
  volver a subir los archivos y avisar al modelo de que el entorno se reinició.
- Pasar al modelo la ruta real de cada archivo y un cargador propio de datos.
- Recomendado: subir un CSV por hoja, generado desde el derivado que Statia ya tiene, en lugar del
  XLSX grande. Evitaría el fallo de memoria y la lectura lenta. **Pendiente de medir.**
- Usar streaming. El navegador corta hoy a los 165 s y un turno activo caduca a los 180 s: hay que
  ampliar ambos límites o desacoplar el turno de la petición.
- Envolver el código para que los errores se impriman o se guarden, y tratar un 400 genérico tras
  una ejecución larga como posible falta de memoria, con mensaje propio y contenedor nuevo.
- Mantener `store: false` y reenviar el historial, que funcionó.

## No probado

- Contenedores de 4 GB o más y CSV grandes.
- Caducidad real a los 20 minutos de inactividad: se simuló borrando el contenedor.
- Streaming en segundo plano en un turno de más de 150 s y reconexión a mitad del turno.
- Varias conversaciones a la vez y otros niveles de razonamiento.
- Otras pruebas estadísticas.

## Repetir la comprobación

```powershell
cd backend; .venv\Scripts\python scripts\check_code_interpreter.py --salida $env:TEMP\statia-ci --fases auto,entorno,base
```

Otras fases: `pequeno`, `decimales`, `libre`, `fondo` y `likert`. El script se detiene al acercarse
a US$1,80 acumulados en la carpeta de salida. La comparación de modos de segundo plano se hizo con
pruebas puntuales que no están en el script.

Documentación consultada: [Code Interpreter](https://developers.openai.com/api/docs/guides/tools-code-interpreter),
[modelo](https://developers.openai.com/api/docs/models/gpt-6.1-terra),
[precios](https://developers.openai.com/api/docs/pricing) y
[segundo plano](https://developers.openai.com/api/docs/guides/background).
