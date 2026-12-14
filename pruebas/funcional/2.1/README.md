# 2.1 CRUD general y tesis

## Objetivo y trazabilidad

Tipo funcional · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/2.1).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Crear un proyecto de cada tipo desde el dashboard, editar un nombre, abrir ambos y borrarlos al cierre.

## Procedimiento y comando

Crear un proyecto de cada tipo, editar un nombre, abrir ambos y borrarlos al cierre.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/2.1/ejecutar.py
```

## Resultado esperado

Persisten tipo y edición; Contexto aparece en tesis; los proyectos creados desaparecen tras su eliminación.

## Riesgo y limpieza

Riesgo de ejecución medio. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Se crearon desde la web un proyecto general y uno de tesis; la edición del nombre persistió tras recargar, solo tesis mostró Contexto y ambos desaparecieron al borrarlos (archivos 204 y fila 200).

- ✔ Persisten el tipo y la edición
- ✔ Contexto aparece en el proyecto de tesis y no en el general
- ✔ Los proyectos creados desaparecen tras su eliminación

[resultado.json](resultado.json) · [consola.txt](consola.txt)
