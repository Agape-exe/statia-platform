"""Ejecutar desde la raíz con backend/.venv/Scripts/python.exe."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from soporte.ejecutar import main  # noqa: E402

if __name__ == "__main__":
    main("4.19")
