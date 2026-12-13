"""Las pruebas del motor de planes siguen vigentes como registro histórico: se ejecutan con su chat activo."""

import gc
import os
import sys
from copy import deepcopy

import pytest

os.environ.setdefault("LEGACY_CHAT", "true")


@pytest.fixture(autouse=True)
def isolate_container():
    """El doble de Terra ejecuta su estilo y su semilla en el intérprete de pytest."""
    matplotlib = sys.modules.get("matplotlib")
    params = None
    if matplotlib is not None:
        params = matplotlib.rcParams.copy()
        for name, value in params.items():
            if isinstance(value, (list, dict)):
                params[name] = deepcopy(value)

    numpy_random = sys.modules.get("numpy.random")
    if numpy_random is not None:
        default_rng, state = numpy_random.default_rng, numpy_random.get_state()

    yield

    if numpy_random is not None:  # statia.iniciar() fija el azar de todo el intérprete.
        numpy_random.default_rng = default_rng
        numpy_random.set_state(state)
    if pyplot := sys.modules.get("matplotlib.pyplot"):
        pyplot.close("all")
    if matplotlib := sys.modules.get("matplotlib"):
        # Si la prueba lo importó por primera vez, rcParamsOrig conserva
        # la configuración de arranque previa al estilo del doble de Terra.
        matplotlib.rcParams.update(params if params is not None else matplotlib.rcParamsOrig)
    gc.collect()
