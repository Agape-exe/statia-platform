# 4.13 Corrección de un formato convertible y descarga XLSX

- **Tipo** · e2e
- **Área** · Datos y resultados
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Revisar un SAV sintético, elegir un cambio, descargar XLSX y comprobar la hoja Etiquetas y el original intacto. Diagnóstico y aplicación requieren dos turnos de corrección.

## Salida esperada

Se descarga una copia XLSX con etiquetas y cambio explícito y el original queda intacto.

## Resultado y estado final

**PASE** · Se descargó y abrió el XLSX real con Datos y Etiquetas. Conservó 60 filas y los perdidos declarados, cambió solo 23 celdas de distrito y el SAV quedó intacto.

[consola.txt](consola.txt) · [diagnostico-sav.png](diagnostico-sav.png) · [copia-xlsx-disponible.png](copia-xlsx-disponible.png) · [observacion.png](observacion.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.

El diagnóstico y la corrección requieren `--autorizar-turno`. La primera lectura de Etiquetas trató filas de ancho variable como si tuvieran cinco columnas. La relectura rellenó las celdas vacías al abrir la misma descarga real y completó el cotejo sin reenviar el SAV.
