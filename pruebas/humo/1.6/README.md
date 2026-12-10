# 1.6 Arranque local, salud y CORS

- **Tipo** · humo
- **Área** · Acceso
- **Severidad** · 1

## Escenario, datos de entrada y entorno

Arrancar Uvicorn y Vite en puertos efímeros. Usar GET de salud y OPTIONS desde el origen de Vite y desde un origen ajeno.

## Salida esperada

Salud devuelve HTTP 200 e identifica al servicio. El preflight local devuelve 200 con permiso de origen y el ajeno devuelve 400 sin él.

## Resultado y estado final

**PASE** · Salud HTTP 200 con identidad de Statia. CORS permitió el origen de Vite (200) y rechazó el origen ajeno (400 sin permiso).

[consola.txt](consola.txt)

## Procedimiento

Ejecutar `ejecutar.py` con el Python de `backend/.venv`. La [matriz](../../README.md) describe los requisitos de ejecución.
