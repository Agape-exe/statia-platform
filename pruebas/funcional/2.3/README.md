# 2.3 Importar, guardar y recuperar contexto de tesis

## Objetivo y trazabilidad

Tipo funcional · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/2.3).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Importar JSON sintético de 100.001 y 100.000 bytes, revisar, confirmar y recargar desde el navegador con Supabase real.

## Procedimiento y comando

Importar los JSON de 100.001 y 100.000 bytes, confirmar y recargar.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/2.3/ejecutar.py
```

## Resultado esperado

Rechaza el exceso, admite el límite exacto como borrador y recupera los dos valores al guardar con confirmación.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · El archivo de 100.001 bytes mostró «El archivo supera los 100 KB permitidos. El borrador se conserva.»; el de 100.000 quedó como borrador sin peticiones y, tras confirmar (PUT 200) y recargar, se recuperaron título y objetivo. Los archivos sintéticos se colocaron en el selector por script, porque el navegador integrado no adjunta archivos.

- ✔ El JSON de 100.001 bytes se rechaza y el borrador no cambia
- ✔ El JSON de 100.000 bytes se admite como borrador sin guardar
- ✔ Al confirmar y recargar se recuperan los dos valores

[resultado.json](resultado.json) · [consola.txt](consola.txt)
