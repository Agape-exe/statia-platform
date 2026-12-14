"""Carga contra https://api.statia.me con la sesión de la cuenta principal («Carga en el despliegue», PLAN.md).

El tráfico concurrente va solo a la API, sin redirecciones y con un tope global de 8 solicitudes por segundo.
El escalonado envía 6 turnos de OpenAI como máximo (1+1+2+2). No guarda cuerpos, identificadores ni credenciales.
"""

import asyncio
import csv
import math
import os
import random
import re
import shutil
import subprocess
import time
from collections import Counter
from uuid import uuid4

import httpx
from soporte.despliegue import API_URL, Campana, cliente
from soporte.local import resultado
from soporte.registro import carpeta

SEMILLA, TOPE = 20261214, 8
ESCALONES = [(10, 60, 300, 1, 1), (25, 60, 300, 1, 1), (30, 60, 300, 2, 2), (50, 120, 300, 2, 2)]
LECTURAS = [("lista", 40), ("pagina", 35), ("perfil", 15), ("notebooks", 10)]
FILAS = 2000
RSS_LOG = re.compile(r"statia_qa_memory id=([0-9a-f]{32}) rss_bytes=(\d+) tree_rss_bytes=(\d+)")


class MemoriaHeroku:
    """Cruza las solicitudes medidas con muestras de RSS del proceso desplegado."""

    def __init__(self):
        self.app = os.environ.get("STATIA_QA_HEROKU_APP", "")
        self.cli = shutil.which("heroku")
        self.ids = set()

    def disponible(self):
        return self.cli and re.fullmatch(r"[a-z0-9][a-z0-9-]*", self.app) and self.logs() is not None

    def headers(self):
        marker = uuid4().hex
        self.ids.add(marker)
        return {"X-Statia-QA-Memory": marker}

    def logs(self):
        try:
            run = subprocess.run([self.cli, "logs", "--app", self.app, "--dyno", "web.1", "--num", "500"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return run.stdout if run.returncode == 0 else None

    def medir(self, arbol=False):
        muestras = {}
        for _ in range(3):
            for marker, rss, tree in RSS_LOG.findall(self.logs() or ""):
                if marker in self.ids:
                    muestras[marker] = int(tree if arbol else rss)
            if muestras.keys() == self.ids:
                break
            time.sleep(2)
        return len(muestras), max(muestras.values(), default=None)


def datos_lectura():
    return "".join(["id,puntaje\n", *(f"{i},{10 + i % 50}\n" for i in range(1, FILAS + 1))]).encode()


def percentil(valores, p):
    ordenados = sorted(valores)
    return round(ordenados[max(math.ceil(p * len(ordenados)) - 1, 0)], 1) if ordenados else None


def preparar_conversacion(ctx, pid):
    """Crea una conversación y responde las preguntas iniciales con acciones que no llaman al modelo."""
    cid = ctx.conversacion(pid)
    for _ in range(3):
        etapa = ctx.api("GET", f"/projects/{pid}/conversations/{cid}").json()["conversation"]["current_stage"]
        accion = {"reuse": "new_files", "instrument": "instrument_no"}.get(etapa)
        if not accion:
            break
        r = ctx.api("POST", f"/projects/{pid}/conversations/{cid}/turns",
                    json={"request_id": str(uuid4()), "content": "", "action": accion})
        if r.status_code != 200:
            raise RuntimeError(f"No se completó la preparación ({r.status_code}){ctx.detalle(r)}.")
    return cid


class Escalon:
    def __init__(self, ctx, escenario, usuarios, rampa, estable):
        self.ctx, self.escenario = ctx, escenario
        self.usuarios, self.rampa, self.estable = usuarios, rampa, estable
        self.muestras, self.ciclos = [], Counter()
        self.detenido, self.pendientes = None, 0
        self.turno_http, self.proxima, self.aplazadas, self.solicitudes = asyncio.Lock(), 0.0, 0, 0
        self.renovacion = asyncio.Lock()
        self.inicio = 0.0

    def ahora(self):
        return time.monotonic() - self.inicio

    def detener(self, motivo):
        if not self.detenido:
            self.detenido = motivo
            print(f"  DETENCIÓN: {motivo}", flush=True)

    async def pedir(self, http, metodo, ruta, **kwargs):
        """Respeta el tope global y devuelve (respuesta o None, milisegundos, clase)."""
        async with self.turno_http:
            espera = self.proxima - time.monotonic()
            if espera > 0:
                if espera > 0.5:
                    self.aplazadas += 1
                await asyncio.sleep(espera)
            self.proxima = time.monotonic() + 1 / TOPE
        async with self.renovacion:
            token = await asyncio.to_thread(self.ctx.token)
        self.solicitudes += 1
        cabeceras = {"Authorization": f"Bearer {token[0]}"}
        reloj = time.monotonic()
        try:
            r = await http.request(metodo, ruta, headers=cabeceras, **kwargs)
        except httpx.TimeoutException:
            return None, (time.monotonic() - reloj) * 1000, "tiempo agotado"
        except httpx.HTTPError:
            return None, (time.monotonic() - reloj) * 1000, "red"
        ms = (time.monotonic() - reloj) * 1000
        if r.status_code == 429:
            self.detener("respuesta 429")
        return r, ms, str(r.status_code)

    def anota(self, operacion, ms, clase, correcto, vu=0, fase=None):
        fase = fase or ("rampa" if self.ahora() < self.rampa else "estable")
        self.muestras.append({"escalon": self.usuarios, "fase": fase, "t_s": round(self.ahora(), 1), "vu": vu,
                              "operacion": operacion, "ms": round(ms, 1), "clase": clase, "correcto": int(correcto)})

    async def lectura(self, http, tipo, vu):
        e = self.escenario
        base = f"/projects/{e['pid']}"
        ruta = {"lista": f"{base}/files", "pagina": f"{base}/files/{e['fid']}/rows?limit=20",
                "perfil": f"{base}/files/{e['fid']}/profile", "notebooks": f"{base}/notebooks"}[tipo]
        r, ms, clase = await self.pedir(http, "GET", ruta)
        correcto = False
        if r is not None and r.status_code == 200:
            try:
                cuerpo = r.json()
                if tipo == "lista":
                    correcto = any(f["id"] == e["fid"] for f in cuerpo)
                elif tipo == "pagina":
                    correcto = len(cuerpo["rows"]) == 20 and [str(v) for v in cuerpo["rows"][0]] == ["1", "11"]
                elif tipo == "perfil":
                    correcto = cuerpo["profile"]["row_count"] == FILAS
                else:
                    ajenas = [i for i in cuerpo["items"] if i["conversation_id"] not in e["conversaciones"]]
                    correcto = not ajenas
            except (ValueError, KeyError, TypeError, IndexError):
                correcto = False
            if not correcto:
                self.detener(f"contenido incorrecto en {tipo}")
        self.anota(tipo, ms, clase, correcto, vu)

    async def usuario(self, http, vu, fin):
        azar = random.Random(SEMILLA * 1000 + self.usuarios * 100 + vu)
        await asyncio.sleep(self.rampa * vu / self.usuarios)
        while not self.detenido and self.ahora() < fin:
            tipo = azar.choices([t for t, _ in LECTURAS], [p for _, p in LECTURAS])[0]
            await self.lectura(http, tipo, vu)
            self.ciclos[vu] += 1
            await asyncio.sleep(azar.uniform(8, 12))

    async def subida(self, http, numero, momento):
        await asyncio.sleep(momento)
        if self.detenido:
            return
        self.pendientes += 1
        pid, cid = self.escenario["pid"], self.escenario["subidas"].pop(0)
        datos = "".join(["id,puntaje\n", *(f"{i},{i % 90}\n" for i in range(1, 8001))]).encode()[:100_000]
        datos = datos[: datos.rfind(b"\n") + 1]
        filas = datos.count(b"\n") - 1
        reloj, correcto, clase = time.monotonic(), False, "sin completar"
        r, ms, clase_envio = await self.pedir(
            http, "POST", f"/projects/{pid}/conversations/{cid}/files",
            files={"file": (f"carga_{self.usuarios}_{numero}.csv", datos)}, data={"file_role": "dataset"})
        self.anota("subida-aceptacion", ms, clase_envio, r is not None and r.status_code == 201)
        if r is not None and r.status_code == 201:
            fid = r.json()["id"]
            while time.monotonic() - reloj < 120:
                s, sms, sclase = await self.pedir(http, "GET", f"/projects/{pid}/files/{fid}/ingestion")
                self.anota("sondeo", sms, sclase, sclase == "200")
                estado = s.json().get("status") if s is not None and s.status_code == 200 else None
                if estado in ("listo", "fallido"):
                    clase = estado
                    break
                await asyncio.sleep(5)
            if clase == "listo":
                p, pms, pclase = await self.pedir(http, "GET", f"/projects/{pid}/files/{fid}/profile")
                self.anota("sondeo", pms, pclase, pclase == "200")
                correcto = p is not None and p.status_code == 200 and p.json()["profile"]["row_count"] == filas
        else:
            clase = clase_envio
        total = (time.monotonic() - reloj) * 1000
        self.anota("subida", total, clase, correcto)
        self.pendientes -= 1
        print(f"  subida {numero}: {clase} en {total / 1000:.1f} s, correcta {correcto}", flush=True)
        if total > 45_000 or not correcto:
            self.detener("una ingesta no terminó correcta en 45 s")

    async def turno(self, http, numero, momento):
        await asyncio.sleep(momento)
        if self.detenido:
            return
        self.pendientes += 1
        pid = self.escenario["pid"]
        cid, nombre, media = self.escenario["turnos"].pop(0)
        base = f"/projects/{pid}/conversations/{cid}"
        solicitud = str(uuid4())
        cuerpo = {"request_id": solicitud, "action": "message",
                  "content": f"Calcula la media de puntaje en {nombre} y dime el valor."}
        reloj, correcto, clase = time.monotonic(), False, "sin completar"
        r, ms, clase_envio = await self.pedir(http, "POST", f"{base}/turns", json=cuerpo)
        self.anota("turno-aceptacion", ms, clase_envio, r is not None and r.status_code == 202)
        if r is not None and r.status_code in (200, 202):
            while time.monotonic() - reloj < 180:
                await asyncio.sleep(5)
                s, sms, sclase = await self.pedir(http, "GET", f"{base}/turns/{solicitud}")
                self.anota("sondeo", sms, sclase, sclase == "200")
                estado = s.json().get("status") if s is not None and s.status_code == 200 else None
                if estado in ("completed", "failed"):
                    clase = estado
                    break
            if clase == "completed":
                c, cms, cclase = await self.pedir(http, "GET", base)
                self.anota("sondeo", cms, cclase, cclase == "200")
                if c is not None and c.status_code == 200:
                    respuestas = [m["content"] for m in c.json()["messages"] if m["role"] == "assistant"]
                    correcto = bool(respuestas) and bool(re.search(rf"(?<!\d){media}(?!\d)", respuestas[-1]))
        else:
            clase = clase_envio
        total = (time.monotonic() - reloj) * 1000
        self.anota("turno", total, clase, correcto)
        self.pendientes -= 1
        print(f"  turno {numero}: {clase} en {total / 1000:.1f} s, correcto {correcto}", flush=True)
        if total > 120_000 or not correcto:
            self.detener("un turno no entregó el resultado correcto en 120 s")

    async def salud(self, http, fin):
        fallos = 0
        while not self.detenido and self.ahora() < fin:
            _, ms, clase = await self.pedir(http, "GET", "/health")
            self.anota("salud", ms, clase, clase == "200")
            fallos = 0 if clase == "200" else fallos + 1
            if fallos >= 2:
                self.detener("dos sondas de salud fallidas")
            await asyncio.sleep(15)

    async def vigilar(self, fin):
        malas = 0
        while not self.detenido and self.ahora() < fin:
            await asyncio.sleep(60)
            desde = self.ahora() - 60
            ventana = [m for m in self.muestras if m["t_s"] >= desde and m["operacion"] in dict(LECTURAS)]
            if len(ventana) < 30:
                malas = 0
                continue
            fallos = sum(not m["correcto"] for m in ventana) / len(ventana)
            lento = percentil([m["ms"] for m in ventana if m["correcto"]], 0.95) or 0
            malas = malas + 1 if fallos > 0.02 or lento > 5000 else 0
            print(f"  t={self.ahora():.0f}s lecturas/min {len(ventana)}, p95 {lento:.0f} ms, "
                  f"fallos {fallos:.1%}", flush=True)
            if malas >= 2:
                self.detener("más de 2 % de fallos o p95 > 5 s en dos ventanas seguidas")

    async def correr(self, subidas, turnos):
        limites = httpx.Limits(max_connections=self.usuarios + 10)
        async with httpx.AsyncClient(base_url=API_URL, timeout=30, follow_redirects=False, trust_env=False,
                                     limits=limites) as http:
            self.inicio = time.monotonic()
            fin = self.rampa + self.estable
            fondo = [asyncio.create_task(self.salud(http, fin)), asyncio.create_task(self.vigilar(fin))]
            trabajos = [asyncio.create_task(self.usuario(http, vu, fin)) for vu in range(self.usuarios)]
            trabajos += [asyncio.create_task(self.turno(http, n + 1, self.rampa + 30 + 15 * n)) for n in range(turnos)]
            trabajos += [asyncio.create_task(self.subida(http, n + 1, self.rampa + 60 + 15 * n))
                         for n in range(subidas)]
            await asyncio.gather(*trabajos)
            for tarea in fondo:
                tarea.cancel()
            await asyncio.gather(*fondo, return_exceptions=True)

    def resumen(self):
        estables = [m for m in self.muestras if m["fase"] == "estable"]
        lecturas = [m for m in estables if m["operacion"] in dict(LECTURAS)]
        por_tipo = {}
        for tipo, _ in LECTURAS:
            de_tipo = [m for m in lecturas if m["operacion"] == tipo]
            buenos = [m["ms"] for m in de_tipo if m["correcto"]]
            por_tipo[tipo] = {"n": len(de_tipo), "p50_ms": percentil(buenos, 0.5), "p95_ms": percentil(buenos, 0.95),
                              "max_ms": max(buenos, default=None), "errores": len(de_tipo) - len(buenos),
                              "por_segundo": round(len(de_tipo) / self.estable, 2)}
        logicas = [m for m in self.muestras if m["operacion"] in (*dict(LECTURAS), "subida", "turno")]
        errores = sum(not m["correcto"] for m in logicas) / len(logicas) if logicas else 1
        ciclos = min((self.ciclos[v] for v in range(self.usuarios)), default=0)
        p50 = percentil([m["ms"] for m in lecturas if m["correcto"]], 0.5)
        criterios = {
            "sin detención": not self.detenido,
            "lecturas": len(lecturas) >= self.usuarios * 12,
            "12 ciclos por sesión": ciclos >= 12,
            "p50 ≤ 800 ms": p50 is not None and p50 <= 800,
            "p95 por tipo ≤ 2500 ms": all(t["p95_ms"] is not None and t["p95_ms"] <= 2500 for t in por_tipo.values()),
            "error ≤ 1 %": errores <= 0.01,
            "sin pendientes": self.pendientes == 0,
        }
        return {"usuarios": self.usuarios, "lecturas_estables": len(lecturas), "p50_ms": p50, "por_tipo": por_tipo,
                "tasa_error": round(errores, 4), "ciclos_minimos": ciclos, "solicitudes": self.solicitudes,
                "aplazadas": self.aplazadas, "detenido": self.detenido,
                "subidas_s": [round(m["ms"] / 1000, 1) for m in logicas if m["operacion"] == "subida"],
                "turnos_s": [round(m["ms"] / 1000, 1) for m in logicas if m["operacion"] == "turno"],
                "turnos_correctos": sum(m["correcto"] for m in logicas if m["operacion"] == "turno"),
                "cumple": all(criterios.values()), "incumplidos": [n for n, c in criterios.items() if not c]}


def guardar_muestras(caso, muestras):
    destino = carpeta(caso) / "muestras.csv"
    with destino.open("w", encoding="utf-8", newline="") as salida:
        escritor = csv.DictWriter(salida, fieldnames=list(muestras[0]), lineterminator="\n")
        escritor.writeheader()
        escritor.writerows(muestras)


def escalones(caso):
    with cliente() as http:
        ctx = Campana(caso, http)
        ctx.token()
        lineas, criterios, muestras, resumenes, limpieza = [], [], [], [], ""
        try:
            pid = ctx.proyecto(alias="carga")
            conversaciones = []
            lectura = preparar_conversacion(ctx, pid)
            conversaciones.append(lectura)
            _, archivo = ctx.subir(pid, "lectura.csv", datos_lectura(), lectura)
            if not archivo or archivo["estado"].get("status") != "listo":
                raise RuntimeError("El dataset de lectura no quedó listo.")
            turnos = []
            for k in range(1, 7):
                cid = preparar_conversacion(ctx, pid)
                conversaciones.append(cid)
                nombre = f"turno{k}.csv"
                datos = f"id,puntaje\n1,{10 + k}\n2,{20 + k}\n3,{30 + k}\n4,{40 + k}\n".encode()
                ctx.subir(pid, nombre, datos, cid)
                turnos.append((cid, nombre, 25 + k))
            subidas = [preparar_conversacion(ctx, pid) for _ in range(6)]
            conversaciones += subidas
            escenario = {"pid": pid, "fid": archivo["id"], "turnos": turnos, "subidas": subidas,
                         "conversaciones": set(conversaciones)}
            for usuarios, rampa, estable, cuantas_subidas, cuantos_turnos in ESCALONES:
                antes = http.get(f"{API_URL}/health")
                print(f"Escalón {usuarios}: salud {antes.status_code}, "
                      f"{antes.elapsed.total_seconds() * 1000:.0f} ms", flush=True)
                paso = Escalon(ctx, escenario, usuarios, rampa, estable)
                asyncio.run(paso.correr(cuantas_subidas, cuantos_turnos))
                despues = http.get(f"{API_URL}/health")
                resumen = paso.resumen()
                resumen["salud"] = [antes.status_code, round(antes.elapsed.total_seconds() * 1000),
                                    despues.status_code, round(despues.elapsed.total_seconds() * 1000)]
                muestras += paso.muestras
                resumenes.append(resumen)
                lineas.append(f"{usuarios} usuarios: {resumen}")
                print(f"  {resumen['cumple']} {resumen['incumplidos']}", flush=True)
                criterios.append((f"El escalón de {usuarios} cumple los umbrales", resumen["cumple"]))
                if not resumen["cumple"]:
                    lineas.append("No se inicia el escalón siguiente.")
                    break
        finally:
            if muestras:
                guardar_muestras(caso, muestras)
            limpieza = ctx.limpiar()
    for usuarios, *_ in ESCALONES[len(resumenes):]:
        criterios.append((f"El escalón de {usuarios} cumple los umbrales", None))
    enviados = sum(m["operacion"] == "turno" for m in muestras)
    partes = [f"{r['usuarios']}: {r['lecturas_estables']} lecturas, p50 {r['p50_ms']} ms, "
              f"p95 máx. {max((t['p95_ms'] or 0) for t in r['por_tipo'].values())} ms, error {r['tasa_error']:.2%}"
              f"{'' if r['cumple'] else ' (no cumple: ' + ', '.join(r['incumplidos']) + ')'}" for r in resumenes]
    obtenido = (f"{'; '.join(partes)}. Turnos de OpenAI enviados: {enviados}. "
                "Memoria y reinicios del servidor no observables.")
    return resultado(criterios, obtenido, "\n".join([*ctx.lineas, *lineas]), limpieza=limpieza,
                     metricas={"escalones": resumenes, "turnos_openai": enviados}, evidencia=("muestras.csv",))


async def rafaga(peticiones, concurrencia):
    semaforo = asyncio.Semaphore(concurrencia)
    async with httpx.AsyncClient(base_url=API_URL, timeout=30, follow_redirects=False, trust_env=False) as http:
        async def una(ruta, cabeceras):
            async with semaforo:
                reloj = time.monotonic()
                r = await http.get(ruta, headers=cabeceras)
                return ruta, r.status_code, (time.monotonic() - reloj) * 1000

        return await asyncio.gather(*(una(*p) for p in peticiones))


def sonda(caso):
    memoria = MemoriaHeroku()
    if not memoria.disponible():
        print("Falta acceso a los logs de Heroku (ver DEPLOYMENT.md).")
        return None
    peticiones = [("/health" if i % 2 == 0 else f"/projects/{uuid4()}/files", memoria.headers()) for i in range(30)]
    hechas = asyncio.run(rafaga(peticiones, 10))
    salud = [s for r, s, _ in hechas if r == "/health"]
    lista = [s for r, s, _ in hechas if r != "/health"]
    tiempos = [ms for _, _, ms in hechas]
    p50, p95 = percentil(tiempos, 0.5), percentil(tiempos, 0.95)
    muestras, rss = memoria.medir()
    texto = (f"30 solicitudes con concurrencia 10: salud {Counter(salud)}, lista sin credencial {Counter(lista)}; "
             f"mediana {p50} ms, p95 {p95} ms. {resumen_rss(muestras, 30, rss, 'Uvicorn')}")
    criterios = [("Salud responde 200 y la lista sin credencial 401", set(salud) == {200} and set(lista) == {401}),
                 ("Se miden mediana y p95", p95 is not None), ("Se mide la memoria de Uvicorn", True if muestras == 30 else None)]
    return resultado(criterios, texto, texto, limpieza="Solo lecturas; no se creó nada.",
                     metricas={"p50_ms": p50, "p95_ms": p95, "rss_uvicorn_bytes": rss, "muestras_rss": muestras})


def resumen_rss(muestras, esperadas, rss, proceso):
    if rss is None:
        return f"Heroku no registró muestras de RSS de {proceso} para estas solicitudes."
    return f"RSS máximo muestreado de {proceso}: {rss / 1048576:.1f} MiB ({muestras}/{esperadas} solicitudes)."


def exploracion(caso):
    memoria = MemoriaHeroku()
    if not memoria.disponible():
        print("Falta acceso a los logs de Heroku (ver DEPLOYMENT.md).")
        return None
    with cliente() as http:
        ctx = Campana(caso, http)
        ctx.token()
        lineas, tiempos, cuerpos, estados = [], [], [], []
        try:
            pid = ctx.proyecto()
            _, archivo = ctx.subir(pid, "exploracion.csv", datos_lectura())
            for i in range(4):
                r = ctx.api("GET", f"/projects/{pid}/files/{archivo['id']}/exploration", headers=memoria.headers())
                tiempos.append(round(r.elapsed.total_seconds() * 1000, 1))
                estados.append(r.status_code)
                cuerpos.append(r.content)
                lineas.append(f"Consulta {i + 1} ({'inicial' if i == 0 else 'repetida'}) → {r.status_code}, "
                              f"{tiempos[-1]} ms, {len(r.content)} bytes")
        finally:
            limpieza = ctx.limpiar()
    mediana = percentil(tiempos[1:], 0.5)
    muestras, rss = memoria.medir(arbol=True)
    criterios = [("Las cuatro consultas devuelven 200 y el mismo perfil",
                  estados == [200] * 4 and len(set(cuerpos)) == 1),
                 ("Se registran los tiempos inicial y repetidos", len(tiempos) == 4),
                 ("Se registra la memoria", True if muestras == 4 else None)]
    texto = (f"Cuatro exploraciones del mismo derivado: inicial {tiempos[0]} ms, mediana repetida {mediana} ms. "
             f"{resumen_rss(muestras, 4, rss, 'Uvicorn y sus descendientes')}")
    return resultado(criterios, texto, "\n".join([*ctx.lineas, *lineas, texto]), limpieza=limpieza,
                     metricas={"inicial_ms": tiempos[0], "repetida_p50_ms": mediana,
                               "rss_arbol_bytes": rss, "muestras_rss": muestras})


CARGA = {"4.4": sonda, "4.16": escalones, "4.17": exploracion}
