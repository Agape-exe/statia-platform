# Matriz de pruebas de Statia Platform

Campaña `C1-2026-12-14` · despliegue `108606e` de `develop` · [plan](PLAN.md) · [estado y continuación](CONTINUAR.md) · [ejecuciones anteriores](https://github.com/Agape-exe/statia-platform/tree/108606e667ce687f3e5534e780ef46948d2f12bb/pruebas).

**104 casos** · 0 PASE, 0 FALLA, 0 OBSERVADO, 104 NO EJECUTADO.

| Tipo | PASE | FALLA | OBSERVADO | NO EJECUTADO | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| humo | 0 | 0 | 0 | 9 | 9 |
| caja-negra | 0 | 0 | 0 | 19 | 19 |
| funcional | 0 | 0 | 0 | 17 | 17 |
| e2e | 0 | 0 | 0 | 9 | 9 |
| unitaria | 0 | 0 | 0 | 13 | 13 |
| integracion | 0 | 0 | 0 | 12 | 12 |
| caja-blanca | 0 | 0 | 0 | 11 | 11 |
| carga | 0 | 0 | 0 | 6 | 6 |
| agentes | 0 | 0 | 0 | 8 | 8 |

PASE cumple todos los criterios. FALLA incumple al menos uno. OBSERVADO es evidencia parcial. NO EJECUTADO todavía no tiene ejecución en esta campaña. La severidad va de 1 (crítica) a 2 (acotada).

| Caso | Caso de uso | Área | Tipo | Entorno | Estado | Severidad | Resultado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [1](humo/1/README.md) | Arranque y protección mínima | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.1](caja-negra/1.1/README.md) | Equivalencias de inicio de sesión | Acceso | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.2](caja-negra/1.2/README.md) | Límites de contraseña en registro | Acceso | caja-negra | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.3](funcional/1.3/README.md) | Inicio de sesión confirmado | Acceso | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.4](e2e/1.4/README.md) | Registro, confirmación y primer ingreso | Acceso | e2e | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.5](funcional/1.5/README.md) | Cierre de sesión y retorno a ruta privada | Acceso | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.6](humo/1.6/README.md) | Arranque local, salud y CORS | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.7](humo/1.7/README.md) | Pantalla de acceso desde Datos sin sesión | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.8](humo/1.8/README.md) | Disponibilidad de Supabase Auth | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.9](humo/1.9/README.md) | Lectura mínima de BD y Storage | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.10](humo/1.10/README.md) | Primer listado del panel tras autenticarse | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.11](humo/1.11/README.md) | Presencia de la clave de OpenAI | Acceso | humo | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.12](humo/1.12/README.md) | Disponibilidad pública de API y aplicación | Acceso | humo | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.13](caja-negra/1.13/README.md) | Sintaxis de correo y contraseña vacía | Acceso | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.14](unitaria/1.14/README.md) | API de FastAPI en ASGI | Acceso | unitaria | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.15](unitaria/1.15/README.md) | Núcleo de configuración y autenticación | Acceso | unitaria | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.16](caja-blanca/1.16/README.md) | Ramas de validación de sesión | Acceso | caja-blanca | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.17](caja-blanca/1.17/README.md) | Ramas de configuración | Acceso | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [1.18](e2e/1.18/README.md) | Cerrar sesión y retomar una conversación | Acceso | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.19](integracion/1.19/README.md) | Rutas privadas sin credencial | Acceso | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [1.20](integracion/1.20/README.md) | Rechazo de un token inválido | Acceso | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2](unitaria/2/README.md) | Suite de frontend | Proyectos y contexto | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.1](funcional/2.1/README.md) | CRUD general y tesis | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.2](caja-negra/2.2/README.md) | Límites del contrato de contexto | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.3](funcional/2.3/README.md) | Importar, guardar y recuperar contexto de tesis | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.4](integracion/2.4/README.md) | Aislamiento RLS entre dos cuentas | Proyectos y contexto | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.5](integracion/2.5/README.md) | Migraciones y políticas en PostgreSQL local | Proyectos y contexto | integracion | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.6](unitaria/2.6/README.md) | Contratos de modelos del backend | Proyectos y contexto | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.7](unitaria/2.7/README.md) | Componentes React de conversación y resultados | Proyectos y contexto | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.8](caja-negra/2.8/README.md) | Nombre de proyecto vacío o con espacios | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.9](caja-negra/2.9/README.md) | Límite de 120 caracteres en nombre | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.10](caja-negra/2.10/README.md) | Límite de 2.000 caracteres en descripción | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.11](caja-negra/2.11/README.md) | Longitud total exacta del contexto | Proyectos y contexto | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.12](unitaria/2.12/README.md) | Páginas de acceso, panel y espacio de trabajo | Proyectos y contexto | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.13](unitaria/2.13/README.md) | Servicio frontend de cambios a CSV | Proyectos y contexto | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.14](unitaria/2.14/README.md) | Biblioteca frontend de transporte y procedencia | Proyectos y contexto | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.15](caja-blanca/2.15/README.md) | Ramas de contexto de investigación | Proyectos y contexto | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.16](funcional/2.16/README.md) | Guardar y cancelar cambios de descripción | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.17](funcional/2.17/README.md) | Confirmación y alcance del borrado | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.18](funcional/2.18/README.md) | Tipo bloqueado al editar | Proyectos y contexto | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [2.19](e2e/2.19/README.md) | Proyecto general con recuento verificable | Proyectos y contexto | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.20](e2e/2.20/README.md) | Proyecto de tesis con contexto y análisis | Proyectos y contexto | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.21](integracion/2.21/README.md) | Acceso a contenido de un archivo ajeno | Proyectos y contexto | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.22](integracion/2.22/README.md) | Reaplicación ordenada de migraciones en base nueva | Proyectos y contexto | integracion | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [2.23](integracion/2.23/README.md) | Permisos de borrado de objetos en PostgreSQL | Proyectos y contexto | integracion | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3](unitaria/3/README.md) | Suite de backend | Ingesta e instrumentos | unitaria | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3.1](caja-blanca/3.1/README.md) | Cobertura de ramas de lectura y contexto | Ingesta e instrumentos | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.2](caja-negra/3.2/README.md) | Lectura tolerante de CSV | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.3](caja-negra/3.3/README.md) | Formatos estadísticos y no admitidos | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.4](funcional/3.4/README.md) | Adjuntar instrumento y dataset | Ingesta e instrumentos | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3.5](caja-negra/3.5/README.md) | Límite de tamaño de carga | Ingesta e instrumentos | caja-negra | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.6](unitaria/3.6/README.md) | Servicios de perfilado y tipos de datos | Ingesta e instrumentos | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.7](unitaria/3.7/README.md) | Servicios de instrumentos | Ingesta e instrumentos | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.8](caja-blanca/3.8/README.md) | Ramas de lectura de CSV | Ingesta e instrumentos | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.9](caja-blanca/3.9/README.md) | Ramas de formatos estadísticos | Ingesta e instrumentos | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.10](caja-blanca/3.10/README.md) | Ramas de ingesta y seguimiento | Ingesta e instrumentos | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.11](caja-blanca/3.11/README.md) | Ramas de perfilado de columnas | Ingesta e instrumentos | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.12](caja-blanca/3.12/README.md) | Ramas de extracción de instrumentos | Ingesta e instrumentos | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.13](caja-negra/3.13/README.md) | CSV de cero bytes | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.14](caja-negra/3.14/README.md) | CSV con encabezados y sin registros | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.15](caja-negra/3.15/README.md) | Contenido binario con nombre CSV | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.16](caja-negra/3.16/README.md) | Tres encabezados duplicados en CSV | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.17](caja-negra/3.17/README.md) | Barras verticales con BOM y UTF-16 sin BOM | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.18](caja-negra/3.18/README.md) | Dataset ARFF no admitido | Ingesta e instrumentos | caja-negra | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.19](caja-negra/3.19/README.md) | Máximo de filas en CSV | Ingesta e instrumentos | caja-negra | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [3.20](e2e/3.20/README.md) | Dataset sin instrumento hasta Datos | Ingesta e instrumentos | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [3.21](integracion/3.21/README.md) | Objeto privado en Supabase Storage | Ingesta e instrumentos | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4](funcional/4/README.md) | Explorar y descargar original | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.1](funcional/4.1/README.md) | Corregir dataset y conservar original | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.2](e2e/4.2/README.md) | Chat, análisis y descarga de resultados | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.3](carga/4.3/README.md) | Ingesta y consulta con datos grandes | Datos y resultados | carga | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.4](carga/4.4/README.md) | Concurrencia HTTP sin OpenAI | Datos y resultados | carga | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.5](unitaria/4.5/README.md) | Contrato de exportación de resultados | Datos y resultados | unitaria | local/CI | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.6](caja-blanca/4.6/README.md) | Ramas de exportación de resultados | Datos y resultados | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.7](funcional/4.7/README.md) | Estados vacíos de Datos y Resultados | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.8](funcional/4.8/README.md) | Error de listado y recuperación al reintentar | Datos y resultados | funcional | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.9](funcional/4.9/README.md) | Descarga original de un instrumento Excel | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.10](funcional/4.10/README.md) | Buscar archivos con acentos y recargar listado | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.11](funcional/4.11/README.md) | Corregir dataset con formatos no admitidos | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.12](funcional/4.12/README.md) | Filtrar y recuperar un análisis tras recargar | Datos y resultados | funcional | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.13](e2e/4.13/README.md) | Corrección de un formato convertible y descarga XLSX | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.14](e2e/4.14/README.md) | Volver a un libro multihoja después de recargar | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.15](carga/4.15/README.md) | Derivación en tres tamaños de archivo de prueba | Datos y resultados | carga | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.16](carga/4.16/README.md) | Registros concurrentes con sesión y sin IA | Datos y resultados | carga | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.17](carga/4.17/README.md) | Exploración inicial y repetida | Datos y resultados | carga | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.18](carga/4.18/README.md) | Memoria al recorrer todas las hojas | Datos y resultados | carga | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.19](funcional/4.19/README.md) | Consultar y descargar un notebook | Datos y resultados | funcional | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.20](caja-negra/4.20/README.md) | Archivo original exigido por el notebook | Datos y resultados | caja-negra | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.21](integracion/4.21/README.md) | Coherencia entre chat, Resultados y Notebooks | Datos y resultados | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.22](e2e/4.22/README.md) | Del CSV al notebook ejecutado fuera de Statia | Datos y resultados | e2e | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.23](humo/4.23/README.md) | Notebooks vacío y protegido | Datos y resultados | humo | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.24](integracion/4.24/README.md) | Aislamiento de Notebooks entre cuentas | Datos y resultados | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [4.25](unitaria/4.25/README.md) | Selecciones de Notebooks | Datos y resultados | unitaria | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [4.26](caja-blanca/4.26/README.md) | Ramas de generación de notebooks | Datos y resultados | caja-blanca | local/CI | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5](integracion/5/README.md) | Integración de FastAPI con OpenAI | Terra | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.1](agentes/5.1/README.md) | Espera inicial y descripción sin análisis | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.2](agentes/5.2/README.md) | Resultado verificado y código oculto | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.3](agentes/5.3/README.md) | Correspondencia y discrepancia de instrumento | Terra | agentes | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5.4](agentes/5.4/README.md) | Columna inexistente | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.5](agentes/5.5/README.md) | Ajustes de lectura declarados | Terra | agentes | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5.6](integracion/5.6/README.md) | Trazabilidad cruzada de la salida histórica de OpenAI | Terra | integracion | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.7](agentes/5.7/README.md) | Aclaración ante una petición ambigua | Terra | agentes | despliegue | NO EJECUTADO | 2 | Sin ejecución en esta campaña. |
| [5.8](agentes/5.8/README.md) | Análisis de tesis sin instrumento | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
| [5.9](agentes/5.9/README.md) | Gráfico verificado y recuperable | Terra | agentes | despliegue | NO EJECUTADO | 1 | Sin ejecución en esta campaña. |
