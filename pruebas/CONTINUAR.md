# Continuación de las pruebas de despliegue

## Estado al 14 de diciembre de 2026

| Sesión | Estado |
| --- | --- |
| 1 · Auditoría y diseño | Terminada. [Plan](PLAN.md) aprobado con ajustes. |
| 2 · Preparación y ejecución | **En curso.** 39 casos `PASE`, 0 `FALLA`, 65 `NO EJECUTADO`. [Índice](README.md). |
| 3 · Informes y entrega | Pendiente. |

PR en borrador: [#47](https://github.com/Agape-exe/statia-platform/pull/47), rama `test/pruebas-despliegue`. No fusionar. Commits en español como `Melissa Yengle <188636097+Agape-exe@users.noreply.github.com>`, sin líneas de coautoría ni de herramientas; `gh` con la cuenta `Agape-exe` (comprobar antes de cada operación).

## Reglas de la usuaria

- No escribir contraseñas. En el navegador inicia sesión ella; para los scripts ejecuta ella `soporte/sesion.py`. Borrar la sesión al terminar.
- No mostrar ni guardar contraseñas, tokens ni correos.
- Antes de gastar turnos de OpenAI o lanzar **cada** escalón de carga, decir cuánto y esperar permiso.
- Un fallo se registra como `FALLA` y se avisa. No repetir hasta que pase ni corregir la aplicación sin permiso.
- Solo datos ficticios y borrar al final lo creado.
- Caso `1.4`: lo hace ella a mano cuando se le pida.

## Hecho en la sesión 2

- Publicado = `develop` (`108606e`): detalle en [campana.json](campana.json).
- `pruebas/` ordenado: 104 fichas con el mismo formato; ejecutores en `soporte/`; matriz con `4.19`–`4.26`. La campaña anterior está en `108606e`.
- Ejecutados 34 casos locales y 5 del despliegue sin sesión (`1`, `1.6`, `1.7`, `1.12`, `1.13`).
- Pruebas nuevas en `frontend/src/test/`: `registro-limites` (caso `1.2`) y `datos-reintento` (caso `4.8`).
- Sin turnos de OpenAI, sin carga, sin recursos creados en el despliegue.

## Siguiente

1. **Caso `3`** (suite de backend). Lee la corrida de CI: `backend/.venv/Scripts/python.exe pruebas/unitaria/3/ejecutar.py`. Devuelve `NO EJECUTADO` mientras no haya una corrida terminada con el mismo `backend/`; toma la más antigua.
2. **Sesión.** La usuaria ejecuta desde la raíz `backend/.venv/Scripts/python.exe pruebas/soporte/sesion.py`. Deja `~/.statia-qa/sesion.json` (fuera del repositorio). Al cerrar la campaña: el mismo comando con `--borrar`.
3. **Casos por API** (`modo` `api` en `soporte/casos.py`). Faltan sus funciones en `soporte/despliegue.py`; solo existen `1.6` y `1.12`. Deben crear proyectos `QA-TALLER-C1-<alias>`, inventariarlos y borrarlos por el flujo del producto (`DELETE /projects/{id}/files` y luego el proyecto).
4. **Casos de navegador.** La usuaria inicia sesión. El ejecutor muestra el procedimiento y registra lo observado, que se le pasa por la entrada estándar como JSON: `{"criterios": [["texto", true]], "obtenido": "…", "consola": "…"}`. `1.1` necesita que ella escriba la contraseña incorrecta. El navegador integrado no adjunta archivos: para `3.4`, `3.20`, `4.9`, `4.11`, `4.14` y `4.22` acordar si los adjunta ella o se usa Claude in Chrome.
5. **OpenAI (pedir permiso).** Presupuesto del plan: 19 turnos de chat y 4 operaciones de corrección.
6. **Carga (pedir permiso por escalón).** 10, 25, 30 y 50 usuarios virtuales con la sesión compartida de la cuenta principal; declararlo como límite. El generador de carga aún no está escrito.
7. Limpiar, verificar la limpieza, borrar la sesión y consolidar.

## Cómo funciona el ejecutor

- `pruebas/<tipo>/<id>/ejecutar.py` devuelve `0` PASE, `1` FALLA, `2` OBSERVADO, `3` NO EJECUTADO.
- Un caso con resultado en la campaña actual no se vuelve a ejecutar.
- `soporte/preparar.py` regenera fichas e índice sin tocar lo ejecutado.
- `pruebas/documentos/` todavía lee el formato anterior; adaptarlo en la sesión 3.

## Sesión 3 · Conciliar y documentar

- Trabajar con los informes y `casos de prueba.xlsx` de `OneDrive\Escritorio\EntregablesTaller`, sobre copias. Mantener la plantilla del curso. No tocar TesisAI ni «Tesis Archivos».
- El ejemplo de Canvas para caja negra sigue sin aparecer; el formato actual es provisional.
- Regenerar los informes y el Excel con los mismos ID, estados, percentiles, cobertura y turnos, citando `resultado.json` y `consola.txt`.
