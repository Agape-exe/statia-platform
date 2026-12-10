# 1.4 Registro, confirmación y primer ingreso

- **Tipo** · e2e
- **Área** · Acceso
- **Severidad** · 2

## Escenario, datos de entrada y entorno

Navegador en `http://localhost:5173`, cuenta autorizada nueva y acceso de la usuaria al enlace de confirmación.

## Salida esperada

El alta avisa que confirme el correo y el titular verifica la cuenta; las credenciales permiten entrar después.

## Resultado y estado final

**PASE** · En la prueba manual en http://localhost:5173 se envió el formulario de registro, se recibió el correo de confirmación de Supabase y, al abrir el enlace, se mostró /dashboard con la sesión iniciada.

- [Formulario de registro](1_formulario.png)
- [Correo de confirmación recibido](2_correo.png)
- [Panel local con la sesión iniciada](3_confirmado_panel.png)

## Hallazgo de configuración

El registro solicita la redirección a `${origen}/dashboard`. En la primera prueba, la URL exacta `http://localhost:5173/dashboard` faltaba en **Redirect URLs** de Supabase Auth y Supabase usó la **Site URL**. La usuaria añadió manualmente esa URL a la lista. Al abrir el enlace después del ajuste, se mostró `http://localhost:5173/dashboard`.

## Procedimiento

La usuaria envió el formulario de registro local con un correo nuevo al que tenía acceso. Abrió el correo de confirmación de Supabase y pulsó el enlace para comprobar que el panel local se abría con la sesión iniciada.
