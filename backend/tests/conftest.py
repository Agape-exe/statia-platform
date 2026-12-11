"""Las pruebas del motor de planes siguen vigentes como registro histórico: se ejecutan con su chat activo."""

import gc
import os
import sys
from copy import deepcopy

import pytest

os.environ.setdefault("LEGACY_CHAT", "true")


@pytest.fixture(autouse=True)
def isolate_matplotlib():
    """El doble de Terra ejecuta su estilo en el intérprete de pytest."""
    matplotlib = sys.modules.get("matplotlib")
    params = None
    if matplotlib is not None:
        params = matplotlib.rcParams.copy()
        for name, value in params.items():
            if isinstance(value, (list, dict)):
                params[name] = deepcopy(value)

    yield

    if pyplot := sys.modules.get("matplotlib.pyplot"):
        pyplot.close("all")
    if matplotlib := sys.modules.get("matplotlib"):
        # Si la prueba lo importó por primera vez, rcParamsOrig conserva
        # la configuración de arranque previa al estilo del doble de Terra.
        matplotlib.rcParams.update(params if params is not None else matplotlib.rcParamsOrig)
    gc.collect()
