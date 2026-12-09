# 2.3 Importar, guardar y recuperar contexto de tesis

- **Tipo** · funcional
- **Área** · Proyectos y contexto
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Importar JSON sintético de 100.001 y 100.000 bytes, revisar, confirmar y recargar desde el navegador con Supabase real.

## Salida esperada

Rechaza el exceso, admite el límite exacto como borrador y recupera los dos valores al guardar con confirmación.

## Resultado y estado final

**PASE** · El navegador rechazó 100.001 bytes y aceptó 100.000. El contexto se guardó al confirmarlo y se recuperó al recargar.

[consola.txt](consola.txt) · [limite-de-importacion.png](limite-de-importacion.png) · [revisar-contexto.png](revisar-contexto.png) · [contexto-confirmado.png](contexto-confirmado.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
