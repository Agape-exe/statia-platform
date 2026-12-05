"""Ajustes comunes de la batería del backend."""

from app.services import analysis_worker

# La barrera conjunta suma el RSS del proceso que hace de API. En producción ese proceso
# nunca carga DuckDB (test_api_process_never_loads_duckdb). En pytest, en cambio, el mismo
# proceso también ejecuta el motor y el perfilador dentro de las pruebas, y en Linux DuckDB
# retiene ~35 MiB ahí. Se concede ese margen solo en pruebas. La barrera del hijo (320 MiB)
# no cambia, y la conjunta real se mide en CI con scripts/measure_analysis_memory.py.
analysis_worker.COMBINED_MEMORY_MB = 500
