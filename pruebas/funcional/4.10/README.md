# 4.10 Buscar archivos con acentos y recargar listado

## Objetivo y trazabilidad

Tipo funcional · área Datos y resultados · severidad 2.

Datos y resultados. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/4.10).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Abrir Datos con más de un archivo sintético conocido. Buscar ENCUESTA con tildes, buscar un nombre que no existe, borrar el filtro y actualizar.

## Procedimiento y comando

Filtrar por nombre con tildes, sin coincidencias, limpiar y actualizar.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/4.10/ejecutar.py
```

## Resultado esperado

La coincidencia ignora tildes y mayúsculas, el término ajeno muestra estado vacío del filtro y el listado real se recupera.

## Riesgo y limpieza

Riesgo de ejecución bajo. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · «ENCUÉSTA» dejó solo encuesta-qa.csv; un término sin coincidencias mostró «Ningún archivo coincide.» y al limpiar y actualizar volvieron los tres archivos.

- ✔ La coincidencia ignora tildes y mayúsculas
- ✔ Un término ajeno muestra el estado vacío del filtro
- ✔ Al limpiar y actualizar se recupera el listado real

[resultado.json](resultado.json) · [consola.txt](consola.txt)
