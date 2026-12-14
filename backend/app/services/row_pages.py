"""Páginas de derivados inmutables, consultadas después de verificar el acceso con RLS."""

from collections import OrderedDict

from app.models.chat import FileRows
from app.services.analysis_worker import run_calculation
from app.services.data_preview import empty_unnamed_columns
from app.services.derived import derived_entry, opened_tables
from app.services.ingestion_worker import limits
from app.services.table_worker import MESSAGES

MAX_BYTES = 4 * 1024 * 1024
MAX_PAGES = 128


class RowPages:
    def __init__(self):
        self.pages = OrderedDict()
        self.size = 0

    def get(self, key):
        if key in self.pages:
            self.pages.move_to_end(key)
            return self.pages[key]
        return None

    def put(self, key, page):
        if key is None or len(page) > MAX_BYTES:
            return
        self.size -= len(self.pages.pop(key, b""))
        while self.size + len(page) > MAX_BYTES or len(self.pages) >= MAX_PAGES:
            self.size -= len(self.pages.popitem(last=False)[1])
        self.pages[key] = page
        self.size += len(page)

    async def read(self, store, state, file, sheet, offset, limit):
        omit = empty_unnamed_columns(file["metadata"], sheet)
        entry = derived_entry(file, sheet)
        key = (file["id"], entry["sha256"], sheet, offset, limit, tuple(omit)) if entry else None
        if (page := self.get(key)) is not None:
            return page
        settings = state.settings
        async with opened_tables(store, settings) as open_table:
            table = await open_table(file, sheet)
            # El trabajo frío sigue acotado a un hijo. Otra petición pudo llenar la página mientras esperábamos.
            async with state.profile_lock:
                if (page := self.get(key)) is not None:
                    return page
                result = await run_calculation(
                    {
                        "table": table,
                        "file_type": file["file_type"],
                        "sheet": sheet,
                        "offset": offset,
                        "limit": limit,
                        "omit": omit,
                        "limits": limits(settings),
                    },
                    timeout=settings.ingest_timeout_seconds,
                    memory_mb=320,
                    module="app.services.table_worker",
                    messages=MESSAGES,
                    output_limit=16 * 1024 * 1024,
                )
                page = FileRows.model_validate(result).model_dump_json().encode()
                # Si solo se pudo leer el original, la página no se identifica con el derivado ausente.
                if "path" in table:
                    self.put(key, page)
                return page
