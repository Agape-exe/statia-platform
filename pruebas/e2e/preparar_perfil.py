"""Abre el perfil persistente para que la propietaria inicie sesión personalmente."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from soporte.navegador import WEB, driver, panel  # noqa: E402


if __name__ == "__main__":
    d = driver()
    try:
        print("Inicia sesión personalmente en la ventana de Selenium. No se registra ni captura la autenticación.",
              flush=True)
        d.get(f"{WEB}/dashboard")
        panel(d, 900)
        print("Panel disponible; el perfil queda preparado.", flush=True)
    finally:
        d.quit()
