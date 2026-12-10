# 4.3 Ingesta y consulta con datos grandes

- **Tipo** · carga
- **Área** · Datos y resultados
- **Severidad** · 2

## Escenario, datos de entrada y entorno

El medidor ejecuta seis CSV sintéticos en Windows. Se conservan los tres escenarios angostos de 1700, 6300 y 200 000 filas (25 MiB), y se comparan tablas de 5000 filas con 300, 500 y 1000 columnas. Se verifica en Statia local con Supabase la descarga del original de 1000 columnas. Se usaron cero turnos de OpenAI.

## Salida esperada

Los CSV angostos y los de 300 y 500 columnas generan perfil, última página de 50 registros y exploración. El de 1000 queda listo con el original y un aviso visible en Datos. La descarga debe coincidir byte a byte. Se registran tiempo y pico de RSS de ingesta.

## Resultado y estado final

**PASE** · Los cinco escenarios con vista previa dieron 50 filas en la última página y completaron la exploración. La tabla de 1000 quedó lista y Datos mostró «Tabla demasiado ancha para la vista previa: se guardó y se analizará desde el original.». La descarga coincidió con los 10.044.001 bytes de la muestra.

| Columnas | Ingesta | RSS hijo | RSS combinado | Vista previa |
| ---: | ---: | ---: | ---: | --- |
| 300 | 7,2 s | 139,2 MiB | 187,0 MiB | Sí |
| 500 | 17,6 s | 199,9 MiB | 249,5 MiB | Sí |
| 1000 | 7,7 s | 46,3 MiB | 98,2 MiB | Se conserva el original |

El diagnóstico previo registró `OutOfMemoryException` al escribir el Parquet. Statia ahora valida los registros de ese tamaño y conserva el original sin iniciar esa escritura. El primer intento de navegador recibió 503 al abrir el chat con Terra deshabilitada. La repetición usó una configuración sin credencial válida y bloqueó antes de FastAPI los envíos que requieren modelo. Al verificar Storage se repitió la lectura con una URL nueva porque el GET inmediato devolvió 200 tras la descarga. El listado quedó vacío y el GET posterior devolvió 400 para los dos objetos exactos.

[Medición repetida](medicion-repetida.txt) · [Aviso y descarga](aviso-y-descarga.txt) · [Captura en Datos](tabla-ancha-en-datos.png) · [Limpieza verificada](limpieza-verificada.txt) · [Diagnóstico](diagnostico.txt) · [Primer intento de navegador](aviso-primer-intento.txt) · [Medición anterior](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La opción `--repetir-aviso` conserva la medición y vuelve a comprobar Datos. La [matriz](../../README.md) describe los requisitos de ejecución.
