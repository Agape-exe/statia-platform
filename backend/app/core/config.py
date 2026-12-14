from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    allowed_origins: str = "http://localhost:5173"
    # Margen antes del router de Heroku. En desarrollo se conserva la espera habitual.
    http_response_timeout_seconds: float = Field(default=0, ge=0, le=25)
    api_docs_enabled: bool = True
    qa_memory_logs: bool = False
    supabase_url: str = ""
    supabase_publishable_key: str = ""
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = Field(default=35, ge=5, le=45)
    gemini_context_chars: int = Field(default=45000, ge=4000, le=100000)
    gemini_max_output_tokens: int = Field(default=7000, ge=256, le=16000)
    openai_api_key: SecretStr = SecretStr("")
    openai_terra_enabled: bool = False
    openai_timeout_seconds: int = Field(default=60, ge=5, le=65)
    openai_max_output_tokens: int = Field(default=12000, ge=256, le=16000)
    # Registro histórico: el motor de planes y Gemini solo se reactivan para sus propias pruebas.
    legacy_chat: bool = False
    ai_requests_per_minute: int = Field(default=20, ge=1, le=120)
    ai_max_requests_per_turn: int = Field(default=4, ge=1, le=4)
    # Datasets: límite prudente medido de extremo a extremo. Supabase Storage Free admite hasta 50 MB
    # por archivo; más exige un plan de pago y ampliar file_size_limit del bucket project-files.
    max_file_bytes: int = Field(default=25 * 1024 * 1024, ge=1024, le=1024 * 1024 * 1024)
    # Límites por tabla u hoja: la ejecución admite además max_execution_cells celdas usadas.
    max_rows: int = Field(default=200_000, ge=1, le=20_000_000)
    max_columns: int = Field(default=1000, ge=1, le=16384)
    max_table_cells: int = Field(default=30_000_000, ge=1, le=500_000_000)
    # Celdas agregadas que una inspección global de un libro XLSX puede examinar.
    max_workbook_cells: int = Field(default=30_000_000, ge=1, le=500_000_000)
    # JSON tabular se interpreta completo en memoria: se conserva un límite propio.
    max_json_bytes: int = Field(default=10 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    # Expansión de instrumentos PDF/DOCX (sin cambios) y de libros XLSX (lectura incremental).
    max_expanded_bytes: int = Field(default=30 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024)
    max_xlsx_expanded_bytes: int = Field(default=768 * 1024 * 1024, ge=1024, le=4 * 1024 * 1024 * 1024)
    # Celdas (filas × columnas usadas por el plan) que una ejecución carga en el proceso acotado.
    # Calibrado en Linux con Python 3.12 (como CI y producción) con scripts/measure_upload_to_result.py:
    # 200 000 filas y 600 000 celdas ≈ 290 MiB en el hijo (barrera 320) y ~392 con la API (barrera 450).
    max_execution_cells: int = Field(default=600_000, ge=1, le=100_000_000)
    # Ingesta en segundo plano: tiempo total del subproceso y memoria de DuckDB por conexión.
    ingest_timeout_seconds: int = Field(default=900, ge=30, le=3600)
    # La subida espera hasta este tiempo al procesamiento; después responde «procesando».
    ingest_wait_seconds: float = Field(default=20, ge=0, le=120)
    duckdb_memory_mb: int = Field(default=96, ge=16, le=4096)
    duckdb_temp_mb: int = Field(default=2048, ge=64, le=65536)
    # Caché local (disco efímero) de derivados verificados por SHA-256 para «Ver datos» y ejecución.
    derived_cache_mb: int = Field(default=512, ge=0, le=65536)
    max_conversation_files: int = Field(default=12, ge=1, le=30)
    missing_value_markers: str = "NA,N/A,null,NaN,None,<NA>"
    # Decisiones explícitas por columna; no se deducen categorías ausentes por su nombre.
    missing_value_overrides: dict[str, list[str]] = Field(default_factory=dict)
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("allowed_origins")
    @classmethod
    def exact_origins(cls, value: str) -> str:
        for origin in (part.strip() for part in value.split(",") if part.strip()):
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in ("http", "https")
                or not parsed.hostname
                or "*" in origin
                or parsed.path
                or parsed.query
                or parsed.fragment
                or parsed.username
                or parsed.password
            ):
                raise ValueError("ALLOWED_ORIGINS requiere orígenes HTTP(S) exactos, sin rutas ni comodines.")
        return value

    @property
    def origins(self) -> list[str]:
        return [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
