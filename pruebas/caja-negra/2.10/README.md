# 2.10 Límite de 2.000 caracteres en descripción

- **Tipo** · caja-negra
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Probar por teclado 1.999, 2.000 y 2.001 caracteres y observar el alta interceptada localmente.

## Salida esperada

Admite 2.000, impide ingresar el carácter 2.001 y envía 2.000 en la solicitud interceptada.

## Resultado y estado final

**PASE** · El campo admitió 2000 caracteres y bloqueó el siguiente. Se interceptó un alta cuyo campo tenía la longitud límite.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt) · [longitud-limite.png](longitud-limite.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
