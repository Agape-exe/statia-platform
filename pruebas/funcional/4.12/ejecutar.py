"""Ejecuta este caso desde el taller."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from taller_chat3 import main

if __name__ == "__main__":
    main(["4.12", *sys.argv[1:]])
