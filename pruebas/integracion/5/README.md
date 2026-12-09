# 5 Integración de FastAPI con OpenAI

- **Tipo** · integracion
- **Área** · Terra
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Reutilizar un turno real del recorrido 4.2, con persistencia en Supabase y respuesta de Terra.

## Salida esperada

El turno completa; el resultado de Code Interpreter pasa por el manifiesto y se recupera de la API.

## Resultado y estado final

**PASE** · Se reutilizó el turno de 4.2: OpenAI ejecutó el cálculo y FastAPI permitió recuperar el manifiesto persistido.

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
