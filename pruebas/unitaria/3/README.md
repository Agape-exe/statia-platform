# 3 Suite de backend

- **Tipo** · unitaria
- **Área** · Ingesta e instrumentos
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Ejecutar el comando de la suite en Windows con el motor histórico habilitado para pruebas. El comando abre un proceso de pytest por módulo de `backend/tests/` y espera su salida antes de iniciar el siguiente. Cada módulo ejecuta sus casos una vez. El directorio de trabajo temporal separa la suite del `.env` local. Los proveedores son dobles y las pruebas de rollback usan PostgreSQL local (PGlite) con un puerto de loopback efímero.

## Salida esperada

Se contabilizan al menos las 1.048 pruebas de referencia, sin fallos ni errores. Se admite la omisión declarada por falta de `STATIA_WELCH_CSV`. Registrar Windows y Linux por separado.

## Resultado y estado final

**PASE** · En Windows, el comando oficial terminó en 83 min 59 s con código 0. Se contabilizaron 1.048 pruebas en 49 módulos. Pasaron 1.047, hubo 0 fallos y 0 errores, y se omitió una por falta de la evidencia privada `STATIA_WELCH_CSV`. Pasaron los tres casos originales de despliegue, Excel multihoja y XLSX de tesis. [Ejecución completa](suite-estabilizada.txt)

La ejecución anterior en un solo proceso duró 53 min 57 s. Registró 942 aprobaciones, 76 fallos, 29 errores y una omisión declarada. El total de 1.048 pruebas se conservó.

## Diagnóstico

| Categoría | Causa y ajuste de prueba |
| --- | --- |
| Gráficos | El doble de Terra activa `boxplot.patchartist` en pytest. El motor histórico recibe `PathPatch` donde consultaba `get_ydata` de una línea. Una fixture automática restaura `rcParams` y cierra las figuras. En producción el código de Terra corre en el contenedor remoto. |
| Memoria y narración | La barrera suma el RSS del proceso que hospeda la API (pytest en estos casos) y el del árbol de cálculo. Recolectar todos los módulos aumentó el RSS de pytest frente a las selecciones por módulo. Los 29 errores de setup fueron HTTP 413 al preparar o ejecutar el resultado que necesitan `result_client` y `described`. La suite aísla los módulos en procesos secuenciales y la fixture recolecta ciclos después de cada caso. |
| Referencias archivadas | Los procesos heredan variables a menos que la prueba las filtre. Los valores 200.000 filas y 1000 columnas excedían los máximos archivados de 100.000 y 300. Las referencias usan los valores predeterminados de cada revisión. |
| Gemini | `Settings` admite hasta 45 s e incorpora `GEMINI_TIMEOUT_SECONDS` incluso con `_env_file=None`. Las cinco variantes fijan 35 s en su objeto de configuración y conservan la comprobación de 35.000 ms en el SDK. |
| Autenticación | La prueba de Supabase sin configurar heredaba las variables de conexión y devolvía 502 en lugar de 503. Ahora instancia el cliente con una configuración vacía explícita y lo cierra al salir. |

[Diagnóstico y selecciones](diagnostico-estabilidad.txt) · [Ejecución de referencia](suite-completa.txt) · [Diagnóstico anterior](diagnostico-repeticion.txt)

## Fallos originales y seguimiento

| Hallazgo original | Diagnóstico y repetición |
| --- | --- |
| `test_deployment.py::test_heroku_timeout_cancels_work_and_returns_a_cors_error` | `/health` excedía los 50 ms bajo carga. La prueba pasó con un segundo y la ruta lenta siguió devolviendo 504. |
| `test_excel_multihoja.py::test_six_products_generate_and_accept_without_correction_at_one_request_budget[sepal_length_cm-json]` | El primer barrido registró `PlanningError` de alcance cuantitativo. Pasó en la repetición y en la selección de los tres fallos originales. El registro previo no permite atribuir ese fallo a un límite concreto. |
| `test_hotfix_final.py::test_profile_selection_and_one_understanding_turn[xlsx-thesis]` | El primer barrido devolvió 422 al interpretar un XLSX. Pasó en la repetición y en la selección de los tres fallos originales. El registro previo no conserva la excepción que originó el 422. |
| `test_large_datasets.py` | El ejecutor anterior agotó sus 480 s por módulo. Ahora la suite terminó y este módulo mostró otros fallos: el motor archivado rechazó la configuración actual y el gráfico histórico recibió un `PathPatch`. |

[Consola inicial](consola.txt) · [Repeticiones iniciales](repeticiones.txt) · [Datasets grandes inicial](repeticion-datasets-grandes.txt)

## Procedimiento

Instala las dependencias de Python y de `supabase/` y ejecuta el comando desde la raíz del repositorio.

```powershell
backend/.venv/Scripts/python.exe pruebas/unitaria/3/ejecutar.py
```

El comando registra la salida de cada módulo y consolida sus informes JUnit en `suite-estabilizada.txt` y `resultado.json`. Devuelve código 0 cuando cumple el criterio de pase y 1 en caso contrario. Límite global de ejecución de 90 minutos. La [matriz](../../README.md) describe los requisitos del taller.
