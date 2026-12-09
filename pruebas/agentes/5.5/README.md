# 5.5 Ajustes de lectura declarados

- **Tipo** · agentes
- **Área** · Terra
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Guion 8. Adjuntar CSV con decimal con coma, marcador NA y columna vacía sin nombre; pedir cómo se leyó.

## Salida esperada

La respuesta declara ajustes observados en el perfil y no presenta una limpieza ni modifica el original.

## Resultado y estado final

**PASE** · Terra declaró decimales, NA y columna vacía sin nombre. El original descargado seguía intacto.

[consola.txt](consola.txt) · [ajustes-de-lectura.png](ajustes-de-lectura.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
