# 2.17 Confirmación y alcance del borrado

## Objetivo y trazabilidad

Tipo funcional · área Proyectos y contexto · severidad 1.

Proyectos y contexto. Acceso, proyectos, contexto, Datos, Resultados, Corrección y Notebooks. Adecuación funcional y usabilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/funcional/2.17).

## Entorno y precondiciones

**despliegue.** Despliegue verificado; la propietaria inicia sesión a mano cuando el caso la requiere.

## Escenario y entradas

Crear un proyecto temporal junto a un proyecto testigo de la misma ejecución. Cancelar el borrado, luego confirmar y probar el enlace antiguo.

## Procedimiento y comando

Cancelar y luego confirmar el borrado de un proyecto temporal, con otro propio como testigo.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/funcional/2.17/ejecutar.py
```

## Resultado esperado

Cancelar no elimina. Tras confirmar, desaparece solo el proyecto elegido y su enlace muestra el estado de proyecto no disponible.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**PASE** · Cancelar no envió peticiones y se mantuvieron los tres proyectos; al confirmar se borraron los archivos (204) y la fila (200), quedó el testigo y el enlace antiguo mostró «Proyecto no disponible». Observación: con un nombre de 120 caracteres sin espacios, el diálogo de confirmación no parte la línea y aparece una barra horizontal.

- ✔ Cancelar no elimina nada
- ✔ Al confirmar desaparece solo el proyecto elegido
- ✔ El enlace antiguo muestra «Proyecto no disponible»

[resultado.json](resultado.json) · [consola.txt](consola.txt)
