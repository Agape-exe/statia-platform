"""Lo ejecuta la propietaria: inicia las dos sesiones de prueba y las guarda fuera del repositorio.

Lee backend/.env y no muestra correos, contraseñas ni tokens.
    python pruebas/soporte/sesion.py            inicia y guarda
    python pruebas/soporte/sesion.py --borrar   cierra las sesiones y elimina el archivo
"""

import json
import sys
from pathlib import Path

import httpx
from dotenv import dotenv_values

ARCHIVO = Path.home() / ".statia-qa" / "sesion.json"
CUENTAS = {"principal": "STATIA_TEST", "segunda": "STATIA_RLS"}


def configuracion():
    valores = dotenv_values(Path(__file__).resolve().parents[2] / "backend" / ".env")
    return valores, valores["SUPABASE_URL"].rstrip("/"), {"apikey": valores["SUPABASE_PUBLISHABLE_KEY"]}


def iniciar():
    valores, url, cabeceras = configuracion()
    sesiones = {}
    with httpx.Client(timeout=30, follow_redirects=False) as c:
        for alias, prefijo in CUENTAS.items():
            correo, clave = valores.get(f"{prefijo}_EMAIL"), valores.get(f"{prefijo}_PASSWORD")
            if not correo or not clave:
                sys.exit(f"Faltan {prefijo}_EMAIL o {prefijo}_PASSWORD en backend/.env.")
            r = c.post(f"{url}/auth/v1/token", params={"grant_type": "password"},
                       json={"email": correo, "password": clave}, headers=cabeceras)
            print(f"Cuenta {alias}: HTTP {r.status_code}")
            if r.status_code != 200:
                sys.exit(f"No se inició la sesión de la cuenta {alias}. No se guardó nada.")
            datos = r.json()
            sesiones[alias] = {k: datos[k] for k in ("access_token", "refresh_token", "expires_at")}
            sesiones[alias]["user_id"] = datos["user"]["id"]
    ARCHIVO.parent.mkdir(exist_ok=True)
    ARCHIVO.write_text(json.dumps(sesiones), encoding="utf-8")
    print(f"Sesiones guardadas en {ARCHIVO.parent.name}/{ARCHIVO.name} dentro de tu carpeta de usuario.")


def borrar():
    if not ARCHIVO.is_file():
        print("No hay archivo de sesión.")
        return
    _, url, cabeceras = configuracion()
    with httpx.Client(timeout=30, follow_redirects=False) as c:
        for alias, sesion in json.loads(ARCHIVO.read_text(encoding="utf-8")).items():
            r = c.post(f"{url}/auth/v1/logout", params={"scope": "local"},
                       headers={**cabeceras, "Authorization": f"Bearer {sesion['access_token']}"})
            print(f"Cierre de la cuenta {alias}: HTTP {r.status_code}")
    ARCHIVO.unlink()
    ARCHIVO.parent.rmdir()
    print("Archivo de sesión eliminado.")


if __name__ == "__main__":
    borrar() if "--borrar" in sys.argv else iniciar()
