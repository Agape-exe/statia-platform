"""Archivos originales y reproducibilidad del chat."""

import numpy as np
from scipy import stats

from app.services import chat_functions


def test_random_calculations_repeat_in_every_execution(tmp_path):
    index = tmp_path / "indice.json"
    index.write_text('{"tablas": []}', encoding="utf-8")

    def sample():
        # iniciar() borra las variables de quien la llama: aquí, las de un espacio vacío.
        exec("iniciar(indice, 'turno')", {"iniciar": chat_functions.iniciar, "indice": str(index)})
        import random

        values = np.arange(20.0)
        boot = stats.bootstrap((values,), np.mean, n_resamples=50)
        return [
            random.random(),
            np.random.normal(),
            np.random.default_rng().normal(),
            np.random.default_rng().normal(),
            float(boot.standard_error),
            float(stats.norm.rvs()),
        ]

    first = sample()
    assert first == sample()
    assert first[2] != first[3]  # Dos generadores sin semilla no devuelven la misma muestra.
    # Una semilla explícita se respeta.
    assert np.random.default_rng(5).normal() == np.random.Generator(np.random.PCG64(5)).normal()
