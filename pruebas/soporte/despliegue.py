"""Casos contra https://api.statia.me y https://app.statia.me por HTTP."""

import httpx

from soporte.local import resultado

API_URL, WEB_URL = "https://api.statia.me", "https://app.statia.me"


def cliente():
    return httpx.Client(timeout=30, follow_redirects=False, trust_env=False)


def salud_y_cors(caso):
    lineas, criterios = [], []
    with cliente() as c:
        salud = c.get(f"{API_URL}/health")
        cuerpo = salud.json()
        lineas.append(f"GET /health → {salud.status_code} {cuerpo}")
        criterios.append(("Salud 200 e identidad del servicio",
                          salud.status_code == 200 and cuerpo == {"status": "ok", "service": "statia-platform-api"}))
        for origen, esperado, permitido, nombre in [
            (WEB_URL, 200, WEB_URL, "El preflight de la web publicada permite su origen"),
            ("https://origen-ajeno.invalid", 400, None, "El preflight de un origen ajeno se rechaza sin permiso"),
        ]:
            r = c.options(f"{API_URL}/health", headers={"Origin": origen, "Access-Control-Request-Method": "GET",
                                                        "Access-Control-Request-Headers": "authorization"})
            permiso = r.headers.get("access-control-allow-origin")
            lineas.append(f"OPTIONS /health desde {origen} → {r.status_code}, permiso {permiso or 'ausente'}")
            criterios.append((nombre, (r.status_code, permiso) == (esperado, permitido)))
    return resultado(criterios, " · ".join(lineas), "\n".join(lineas), limpieza="Solo lecturas; no se creó nada.")


def disponibilidad(caso):
    lineas, criterios = [], []
    with cliente() as c:
        for url in (f"{API_URL}/health", WEB_URL):
            r = c.get(url)
            tipo = r.headers.get("content-type", "")
            lineas.append(f"GET {url} → {r.status_code} {tipo}")
            correcto = r.status_code == 200 and (
                r.json().get("status") == "ok" if url.endswith("/health") else tipo.startswith("text/html"))
            criterios.append((f"{url} responde lo esperado", correcto))
    return resultado(criterios, " · ".join(lineas), "\n".join(lineas), limpieza="Solo lecturas; no se creó nada.")


API = {"1.6": salud_y_cors, "1.12": disponibilidad}
