# 4.17 Exploración inicial y repetida

## Objetivo y trazabilidad

Tipo carga · área Datos y resultados · severidad 2.

Datos y resultados. Sesiones, latencias, errores, estabilidad y margen. Eficiencia y disponibilidad.

Ejecuciones anteriores de este ID: [revisión histórica](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas/carga/4.17).

## Entorno y precondiciones

**despliegue.** Despliegue verificado y permiso previo para cada escalón.

## Escenario y entradas

Cuatro exploraciones del mismo derivado recién subido a la API publicada.

## Procedimiento y comando

Subir un CSV y pedir cuatro veces su exploración, midiendo cada consulta.

Desde la raíz:

```powershell
backend/.venv/Scripts/python.exe pruebas/carga/4.17/ejecutar.py
```

## Resultado esperado

Todas las consultas devuelven el mismo perfil y se registran tiempos y memoria. No hay umbral de aceleración.

## Riesgo y limpieza

Riesgo de ejecución alto. Solo recursos sintéticos inventariados de la campaña, eliminados al cierre.

## Resultado obtenido y evidencia

**OBSERVADO** · Cuatro exploraciones del mismo derivado: inicial 798.6 ms, mediana repetida 231.5 ms. Memoria del servidor no observable en el despliegue.

- ✔ Las cuatro consultas devuelven 200 y el mismo perfil
- ✔ Se registran los tiempos inicial y repetidos
- — Se registra la memoria

[resultado.json](resultado.json) · [consola.txt](consola.txt)
