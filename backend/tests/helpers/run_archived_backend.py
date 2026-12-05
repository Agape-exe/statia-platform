"""Perfil, preparación y cálculo con un backend dado (actual o archivado), para regresión.

Uso: python run_archived_backend.py <raíz_backend> < peticiones.json
Cada petición es {"op": "profile" | "assess" | "calculate", ...}; la salida es JSON en ASCII.
"""

import base64
import json
import platform
import sys

if sys.platform == "win32":

    def unavailable_wmi(*_):
        raise OSError("WMI no disponible en el host de pruebas")

    platform._wmi_query = unavailable_wmi
sys.path.insert(0, sys.argv[1])

from app.core.config import Settings  # noqa: E402
from app.services.profiling import inspect_file  # noqa: E402
from app.services.statistics.automatic import assess  # noqa: E402
from app.services.statistics.engine import calculate  # noqa: E402

output = []
for item in json.loads(sys.stdin.buffer.read()):
    try:
        if item["op"] == "profile":
            value = inspect_file(
                item["name"],
                base64.b64decode(item["data"]),
                "dataset",
                Settings(_env_file=None, **item.get("limits", {})),
                item.get("sheet"),
            )
        elif item["op"] == "assess":
            value = assess(item["job"])
        else:
            value = calculate(item["job"])[0]
        output.append({"value": value})
    except Exception as exc:  # El mensaje forma parte del contrato comparado.
        output.append({"error": [getattr(exc, "status_code", None), str(getattr(exc, "detail", exc))]})
sys.stdout.buffer.write(json.dumps(output, ensure_ascii=True, sort_keys=True, default=str).encode("ascii"))
