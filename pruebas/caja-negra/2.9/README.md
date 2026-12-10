# 2.9 Límite de 120 caracteres en nombre

- **Tipo** · caja-negra
- **Área** · Proyectos y contexto
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Probar por teclado 119, 120 y 121 caracteres y observar el alta interceptada localmente.

## Salida esperada

Admite 120, impide ingresar el carácter 121 y envía 120 en la solicitud interceptada.

## Resultado y estado final

**PASE** · El campo admitió 120 caracteres y bloqueó el siguiente. Se interceptó un alta cuyo campo tenía la longitud límite.

[consola.txt](consola.txt) · [consola-sandbox.txt](consola-sandbox.txt) · [longitud-limite.png](longitud-limite.png)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
