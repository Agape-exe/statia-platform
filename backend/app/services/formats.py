"""Formatos admitidos, su tipo MIME y qué decir de los que no se admiten."""

from pathlib import PurePath

from fastapi import HTTPException

MIMES = {
    "csv": "text/csv",
    "tsv": "text/tab-separated-values",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "xls": "application/vnd.ms-excel",
    "json": "application/json",
    "sav": "application/x-spss-sav",
    "dta": "application/x-stata-dta",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
WORKBOOKS = ("xlsx", "xls")
STATISTICAL = ("sav", "dta")
DATASETS = ("csv", "tsv", *WORKBOOKS, "json", *STATISTICAL)
INSTRUMENTS = ("pdf", "docx", *WORKBOOKS)
DATASET_NAMES = "CSV, TSV, Excel (XLSX o XLS), JSON, SPSS (SAV) o Stata (DTA)"
ACCEPTED = f"Usa {DATASET_NAMES} para datasets, y PDF, DOCX o Excel (XLSX o XLS) para instrumentos."
IMAGE = "Statia no lee imágenes. Convierte el documento a PDF o DOCX con texto que se pueda seleccionar."
WORD = "Convierte el documento a DOCX o PDF."
CONVERT = {
    "doc": f"El formato Word antiguo .doc no se interpreta. {WORD}",
    "ods": "El formato ODS no se admite. Ábrelo y guárdalo como XLSX.",
    "odt": f"El formato ODT no se admite. {WORD}",
    "rtf": f"El formato RTF no se admite. {WORD}",
    "xlsm": "Los libros con macros (XLSM) no se admiten. Guárdalo en Excel como XLSX.",
    "xlsb": "El formato XLSB no se admite. Guárdalo en Excel como XLSX.",
    "zsav": "El formato ZSAV no se admite. Guárdalo en SPSS como SAV.",
    "por": "El formato POR no se admite. Guárdalo en SPSS como SAV.",
    "txt": "Los archivos TXT no se admiten. Guarda los datos como CSV o TSV, y los documentos como DOCX o PDF.",
    **dict.fromkeys(("png", "jpg", "jpeg", "gif", "bmp", "tif", "tiff", "webp", "heic"), IMAGE),
}


def extension_of(name):
    return PurePath(name).suffix.lower().lstrip(".")


def check_format(name, allowed, message=ACCEPTED):
    """Extensión admitida de un archivo, o un error que dice a qué formato convertirlo."""
    extension = extension_of(name)
    if extension not in allowed:
        raise HTTPException(422, CONVERT.get(extension, message))
    return extension
