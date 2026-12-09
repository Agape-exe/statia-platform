# 3 Suite de backend

- **Tipo** · unitaria
- **Área** · Ingesta e instrumentos
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Ejecutar los módulos existentes de pytest en procesos separados, con pruebas históricas habilitadas por conftest.

## Salida esperada

La suite de backend termina sin fallos. Reportar diferencias Windows/Linux por separado.

## Resultado y estado final

**OBSERVADO** · 49 módulos, 1.023 aprobaciones en los resúmenes iniciales. Tres fallos pasaron al repetirlos por separado. El módulo de datasets grandes se completó en tres ejecuciones, tras el timeout de la primera.

[consola.txt](consola.txt) · [repeticiones.txt](repeticiones.txt) · [repeticion-datasets-grandes.txt](repeticion-datasets-grandes.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
