"""Mide la ingesta y verifica en Datos la descarga del CSV de 1000 columnas."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def verificar_aviso():
    import os
    from tempfile import TemporaryDirectory
    from unittest.mock import patch

    import httpx
    from dotenv import dotenv_values
    from playwright.sync_api import Error as BrowserError
    from playwright.sync_api import expect, sync_playwright
    from registro import redactar
    from taller_chat2 import ORIGINALES, Recorridos
    from vivo import BACKEND, EDGE, Bloqueo, reservar_navegador, servidores

    sys.path.insert(0, str(BACKEND))
    from app.services.text_tables import PreviewTooWide
    from scripts.measure_large_datasets import SCENARIOS, generate

    config = dotenv_values(BACKEND / ".env")
    secretos = tuple(str(v) for v in config.values() if v)
    try:
        with (
            TemporaryDirectory(prefix="statia-ancha-", dir=ORIGINALES) as muestras,
            TemporaryDirectory(prefix="statia-aviso-", ignore_cleanup_errors=True) as temporal,
            reservar_navegador(),
            # Crear la conversación exige Terra configurada. La clave no autentica y el
            # ejecutor de navegador intercepta los envíos al modelo antes de FastAPI.
            patch.dict(os.environ, {"OPENAI_TERRA_ENABLED": "true", "OPENAI_API_KEY": "taller-sin-clave",
                                    "GEMINI_API_KEY": ""}),
            servidores(config, Path(temporal)) as (api, web, pid),
            sync_playwright() as playwright,
        ):
            ruta = Path(muestras) / "tabla-1000-columnas.csv"
            generate(ruta, **SCENARIOS["1000col"])
            original = ruta.read_bytes()
            edge = playwright.chromium.launch(executable_path=str(EDGE), headless=True)
            taller = Recorridos(edge, api, web, pid, config, Path(temporal), {"4.3"})
            taller.caso = "4.3"
            try:
                taller.conversacion_limpia()
                taller.archivos_conocidos(ruta)
                metadata = taller.archivos[ruta.name]["metadata"]
                assert metadata["ingestion"]["status"] == "listo", "El dataset no quedó listo."
                assert not (metadata.get("derived") or {}).get("tables"), "Se generó un derivado inesperado."
                assert metadata["original_only"]["code"] == "too_wide", "La API no publicó el aviso de ancho."
                bloque = taller.datos_archivo(ruta.name)
                expect(bloque.get_by_role("note")).to_have_text(PreviewTooWide.message, timeout=30000)
                expect(bloque.get_by_role("button", name="Ver datos", exact=True)).to_have_count(0)
                descarga = taller.bajar(bloque.get_by_role("button", name="Descargar original"), "descarga.csv")
                assert descarga == original == ruta.read_bytes(), "Los bytes del original y la descarga no coinciden."
                taller.captura("tabla-ancha-en-datos")
                print(f"{PreviewTooWide.message} Descarga idéntica al original ({len(descarga)} bytes).", flush=True)
            finally:
                for linea in taller.registros:
                    print(redactar(linea, secretos), flush=True)
                try:
                    # Reutilizar el borrado comprobado, conservando la salida histórica de este caso.
                    taller.elegidos.clear()
                    taller.cerrar_ejecucion()
                    for linea in taller.limpieza:
                        if linea.startswith("Storage"):
                            print(redactar(linea, secretos), flush=True)
                    assert not any("pendiente" in linea for linea in taller.limpieza), "La limpieza quedó pendiente."
                finally:
                    edge.close()
    except (AssertionError, Bloqueo, BrowserError, httpx.HTTPError, KeyError, OSError, ValueError) as error:
        print(f"{type(error).__name__}: {redactar(str(error), secretos)}", flush=True)
        return 1
    return 0

if __name__ == "__main__":
    if sys.argv[1:] == ["--verificar-aviso"]:
        raise SystemExit(verificar_aviso())
    from ejecutar import carga

    carga(reutilizar_medicion=sys.argv[1:] == ["--repetir-aviso"])
