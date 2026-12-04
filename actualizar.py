#!/usr/bin/env python3
"""Recoge los precios de las subastas de Almería y los deja listos para la app.

Fuentes:
  1. API pública de Pizarra Almería (pizarraalmeria.es): las pizarras diarias de
     CASI, Agroponiente, La Unión, Costa de Almería, Vega Cañada, Agroejido...
     Su aviso legal permite usar la API citando la entidad de cada cotización.
  2. Agrodigital (agrodigital.es), la pizarra que usa su app: todos los cortes de
     la subasta de 13 pizarras (Agroponiente Adra, El Golfo y Poniente, Agroejido,
     CASI, La Unión, Cehorpa, Costa de Almería, Vega Cañada, Agrupa2...). Solo
     guarda 7 días, así que el histórico de cortes se va acumulando aquí.
  3. Web pública de Agroejido: cortes de sus centros (El Ejido, Berja, Dalías).

Cada nombre de producto se separa en variedad, categoría (1ª, 2ª, destrío) y
calibre (G, GG, M, MM...), para no mezclar, por ejemplo, el tomate Daniela MM
con el pera, ni la 2ª de calabacín con la 1ª.

Salida (carpeta data/):
  ultimos.json            últimos 45 días, lo que carga la app
  resumen.json            pequeño: última sesión, para avisos y widget del móvil
  historico/AAAA-MM.json  todo el histórico por meses
"""
import datetime
import glob
import html
import json
import os
import re
import sys
import unicodedata
import urllib.request
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
HIST = os.path.join(DATA, "historico")
API = "https://pizarraalmeria.es/api/precios"
AGROEJIDO = "https://www.agroejido.com/es/pizarra-de-precios?lugar="
AGRODIGITAL = "https://agrodigital.es/wp-json/agroapi"
# pizarras de Agrodigital -> identificador de Pizarra Almería
AD_FUENTES = {"Agroejido": "agroejido-el-ejido", "Agroponiente Poniente": "agroponiente-poniente",
              "CASI": "casi", "La Unión": "la-union", "VegaCañada": "vegacanada-la-canada",
              "Cehorpa": "costa-de-almeria-cehorpa", "Costa de Almería": "costa-de-almeria",
              "Agro San Isidro": "agro-san-isidro", "Agroponiente El Golfo": "agroponiente-el-golfo",
              "Agroponiente Adra": "agroponiente-adra", "Agrupa2": "agrupa2-el-ejido",
              "Agrupa2 Pampanico": "agrupa2-pampanico"}
AD_NOMBRES = {"agrupa2-pampanico": "Agrupa2 · Pampanico"}
UA = "pizarra-personal/2.0 (app personal de consulta)"
DIAS_APP = 45
DIAS_REFRESCO = 21   # días que se vuelven a pedir en cada pasada
VERSION = 3          # si cambia, se rehace todo el histórico


# ---------------------------------------------------------------- descargas
def pedir(url, como_json=True):
    req = urllib.request.Request(url, headers={"User-Agent": UA,
                                               "Accept": "application/json,text/html"})
    with urllib.request.urlopen(req, timeout=90) as r:
        datos = r.read()
    return json.loads(datos) if como_json else datos.decode("utf-8", "replace")


def filas_api(desde):
    """Todas las cotizaciones diarias desde la fecha indicada (incluida)."""
    salida, offset = [], 0
    for _ in range(60):
        resp = pedir(f"{API}?naturaleza=cotizacion&orden=desc&limite=5000&offset={offset}")
        pagina = resp.get("datos") if isinstance(resp, dict) else resp
        if not pagina:
            break
        viejo = False
        for r in pagina:
            f = str(r.get("fecha", ""))[:10]
            if desde and f < desde:
                viejo = True
                continue
            salida.append(r)
        if viejo or not resp.get("has_more"):
            break
        offset += len(pagina)
    return salida


MESES = {m: i + 1 for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}


def filas_agroejido():
    """Pizarras con cortes de los centros de Agroejido."""
    salida = []
    for lugar, fuente in (("El Ejido", "agroejido-el-ejido"), ("Berja", "agroejido-berja"),
                          ("Dalias", "agroejido-dalias")):
        try:
            s = pedir(AGROEJIDO + urllib.request.quote(lugar), como_json=False)
        except Exception as e:  # noqa: BLE001
            print(f"Agroejido {lugar}: {e}")
            continue
        m = re.search(r"<time[^>]*>\s*\w+,\s*(\d+)\s+de\s+(\w+)\s+de\s+(\d{4})", s)
        if not m or m.group(2).lower() not in MESES:
            continue
        fecha = datetime.date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1)))
        if (datetime.date.today() - fecha).days > 10:   # pizarra antigua: centro cerrado
            continue
        for p in re.finditer(r'<td class="producto">\s*<strong>(.*?)</strong>(.*?)</tr>', s, re.S):
            cortes = []
            for v in re.findall(r"<td>(.*?)</td>", p.group(2), re.S):
                v = html.unescape(v).strip().replace(",", ".")
                try:
                    cortes.append(round(float(v), 2))
                except ValueError:
                    pass
            if cortes:
                salida.append({"fecha": fecha.isoformat(), "fuente_id": fuente,
                               "fuente_nombre": "Agroejido · " + lugar.replace("Dalias", "Dalías"),
                               "producto_raw": html.unescape(p.group(1)).strip(),
                               "cortes": cortes})
    return salida


def cortes_de(v, precio=None):
    if isinstance(v, str):
        try:
            v = json.loads(v or "[]")
        except ValueError:
            return []
    out = []
    for x in v or []:
        try:
            out.append(float(x))
        except (TypeError, ValueError):
            pass
    if out and max(out) > 30 and (precio is None or precio < 30):   # vienen en céntimos
        out = [x / 100 for x in out]
    return [round(x, 3) for x in out]


def fecha_ad(t):
    t = str(t or "")
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", t)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else t[:10]


def filas_agrodigital(historial):
    """Pizarras de hoy con todos los cortes; con historial=True, además los 7 días de cada producto."""
    salida, productos = [], set()
    try:
        tablas = pedir(AGRODIGITAL + "/boards")
    except Exception as e:  # noqa: BLE001
        print(f"Agrodigital: {e}")
        return []
    for t in tablas:
        nombre = t.get("name", "")
        fuente = AD_FUENTES.get(nombre)
        if not fuente:
            continue
        try:
            b = pedir(f"{AGRODIGITAL}/boards/{t['id']}")
        except Exception as e:  # noqa: BLE001
            print(f"Agrodigital {nombre}: {e}")
            continue
        for p in b.get("products", []):
            productos.add(p.get("id"))
            precio = float(p["price"]) if p.get("price") not in (None, "") else None
            c = cortes_de(p.get("price_cuts"), precio)
            if c:
                salida.append({"fecha": fecha_ad(p.get("date") or b.get("date")), "fuente_id": fuente,
                               "producto_raw": p.get("name", ""), "cortes": c, "precio": precio})
    if historial:
        for pid in sorted(x for x in productos if x):
            try:
                d = pedir(f"{AGRODIGITAL}/products/{pid}")
            except Exception:  # noqa: BLE001
                continue
            for dia in d.get("boardPrices", []):
                f = fecha_ad(dia.get("date"))
                for b in dia.get("boards", []):
                    fuente = AD_FUENTES.get(b.get("name"))
                    c = cortes_de(b.get("price_cuts"))
                    if fuente and c:
                        salida.append({"fecha": f, "fuente_id": fuente, "producto_raw": d.get("name", ""),
                                       "cortes": c, "precio": None})
    return salida


# ---------------------------------------------------------- nombres de producto
def sin_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


# Sinónimos tras limpiar el nombre (en minúsculas y sin acentos)
SINONIMOS = {
    "berenjena negra": "berenjena larga", "berenjena": "berenjena larga",
    "berenjena larga negra": "berenjena larga", "berenjena larga (negra)": "berenjena larga",
    "berenjena larga rayada": "berenjena rayada", "berenjena reyada": "berenjena rayada",
    "berenjena reayada": "berenjena rayada", "berenjena rayada blanca": "berenjena rayada",
    "berenjena rayada (blanca)": "berenjena rayada",
    "calabacin": "calabacin fino",
    "pepino corto": "pepino espanol", "pepino": "pepino almeria",
    "pimiento italiano": "pimiento italiano verde",
    "pimiento padron verde": "pimiento padron",
    "sweet palermo rojo": "pimiento palermo", "pimiento palermo rojo": "pimiento palermo",
    "pimiento morron amarillo": "pimiento california amarillo",
    "pimiento avenado": "pimiento california avenado",
    "pimiento morron avenado": "pimiento california avenado",
    "tomate ramo": "tomate rama", "tomate cereza (cherry)": "tomate cherry",
    "tomate cereza": "tomate cherry", "tomate liso": "tomate liso (bola)",
    "tomate long life": "tomate larga vida", "tomate pink start": "tomate pink star",
    "otros asurcados": "tomate asurcado", "tirabeques": "tirabeque",
    "guisantes": "guisante", "gisante": "guisante",
    "judia perona": "judia perona larga", "judia strike": "judia stryke",
    "tomate asurcado l vida": "tomate asurcado larga vida", "verd tipif morr": "pimiento morron tipificado",
}
ABREV = [(r"^p\.\s*", "pimiento "), (r"^t\.\s*", "tomate "), (r"\bamar\.?$", "amarillo"),
         (r"\bcalif\.?\b", "california"), (r"\btomate asur\b", "tomate asurcado"),
         (r"\bl vida\b", "larga vida")]
CALIBRES = {"g": "G", "gg": "GG", "ggg": "GGG", "m": "M", "mm": "MM", "mmm": "MMM",
            "c": "C", "p": "P", "gordo": "Gordo", "grueso": "Gordo"}
PRESENTACION = {"carton": "cartón", "granel": "granel", "caja": "caja"}


def separa(raw, categoria=None):
    """'Tomate Daniela MM' -> ('tomate-daniela', '1', 'MM')."""
    t = sin_acentos(str(raw)).lower().strip()
    t = re.sub(r"\s+", " ", t)
    cat = "1"
    if categoria and str(categoria).strip().upper() in ("II", "2", "2A"):
        cat = "2"
    if re.search(r"(^|\s)(2[ºªoa]?|ii|segunda)(\s|$)", t) or re.match(r"^2[ºª]", t):
        cat = "2"
    if re.search(r"\b(destrio|extrio|industria)\b", t):
        cat = "D"
    t = re.sub(r"(^|\s)(1[ºªoa]|2[ºªoa]|i{1,2}|primera|segunda|categoria|destrio|extrio)(?=\s|$)", " ", t)
    for pat, rep in ABREV:
        t = re.sub(pat, rep, t)
    t = re.sub(r"[.,;]+(\s|$)", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    partes = t.split(" ")
    extra = []
    while len(partes) > 2:
        w = partes[-1]
        m = re.fullmatch(r"(\d+)-?(g{1,3}|m{1,3}|c)", w)
        if w in PRESENTACION:
            extra.insert(0, PRESENTACION[partes.pop()])
        elif w in CALIBRES:
            extra.insert(0, CALIBRES[partes.pop()])
        elif m:
            partes.pop()
            extra.insert(0, m.group(1) + " " + m.group(2).upper())
        elif re.fullmatch(r"\d+", w) and len(partes) > 3 and partes[-2] in CALIBRES:
            extra.insert(0, partes.pop())
        else:
            break
    cal = " ".join(extra)
    t = " ".join(partes)
    t = SINONIMOS.get(t, t)
    slug = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return slug, cat, cal


ACENTOS = {"calabacin": "calabacín", "almeria": "Almería", "judia": "judía", "melon": "melón",
           "sandia": "sandía", "brocoli": "brócoli", "frances": "francés", "espanol": "español",
           "holandes": "holandés", "california": "California", "morron": "morrón",
           "padron": "Padrón", "raf": "RAF", "kumato": "Kumato", "garrofon": "garrofón",
           "daniela": "Daniela", "palermo": "Palermo", "helda": "Helda", "emerite": "Emerite",
           "stryke": "Stryke", "xera": "Xera", "tabella": "Tabella", "pinton": "pintón",
           "beef": "beef", "rambo": "Rambo", "rebelion": "Rebelión", "pink": "pink",
           "limon": "limón", "categoria": "categoría", "corazon": "corazón",
           "marron": "marrón", "purpura": "púrpura", "brasilena": "brasileña", "galia": "Galia",
           "cantaloup": "cantaloup", "barbastro": "Barbastro", "cherokee": "Cherokee", "tomachoc": "Tomachoc",
           "potomac": "Potomac", "habanero": "habanero"}


def nombre_bonito(slug):
    t = " ".join(ACENTOS.get(w, w) for w in slug.split("-"))
    t = t.replace("liso bola", "liso (bola)")
    return t[:1].upper() + t[1:]


def familia(slug):
    for f in ("tomate", "pimiento", "pepino", "berenjena", "calabacin", "judia", "melon", "sandia"):
        if slug.startswith(f):
            return f
    if re.match(r"(tirabeque|guisante|haba)", slug):
        return "judia"
    return "otros"


# ------------------------------------------------------------------ montaje
def num(v):
    try:
        return None if v in (None, "", "null") else round(float(v), 3)
    except (TypeError, ValueError):
        return None


def lee_historico():
    filas = {}
    for ruta in glob.glob(os.path.join(HIST, "*.json")):
        if ruta.endswith("indice.json"):
            continue
        with open(ruta, encoding="utf-8") as fh:
            d = json.load(fh)
        for f, lista in d["dias"].items():
            for r in lista:
                filas[(f, r[0], r[1], r[2], r[3])] = r
    return filas


def main():
    hoy = datetime.date.today()
    os.makedirs(HIST, exist_ok=True)
    try:
        with open(os.path.join(DATA, "ultimos.json"), encoding="utf-8") as fh:
            version_ant = json.load(fh).get("version")
    except (OSError, ValueError):
        version_ant = None
    primera_vez = not os.path.exists(os.path.join(HIST, "indice.json")) or version_ant != VERSION
    if primera_vez:
        for viejo in glob.glob(os.path.join(HIST, "*.json")):
            os.remove(viejo)
    desde = None if primera_vez else (hoy - datetime.timedelta(days=DIAS_REFRESCO)).isoformat()

    api = filas_api(desde)
    estado_ruta = os.path.join(DATA, "estado.json")
    try:
        with open(estado_ruta, encoding="utf-8") as fh:
            estado = json.load(fh)
    except (OSError, ValueError):
        estado = {}
    hist_ad = estado.get("agrodigital_historial") != hoy.isoformat()
    ad = filas_agrodigital(hist_ad)
    if hist_ad and ad:
        estado["agrodigital_historial"] = hoy.isoformat()
    os.makedirs(DATA, exist_ok=True)
    with open(estado_ruta, "w", encoding="utf-8") as fh:
        json.dump(estado, fh)
    web = ad + filas_agroejido()
    print(f"API: {len(api)} filas · con cortes: {len(web)} filas (Agrodigital {len(ad)})")
    if not api and not web:
        print("AVISO: no llegaron datos; se mantiene lo anterior.")
        return 0

    fuentes, alias = {}, {}
    try:
        with open(os.path.join(DATA, "ultimos.json"), encoding="utf-8") as fh:
            prev = json.load(fh)
        fuentes.update(dict(prev.get("fuentes", [])))
    except (OSError, ValueError):
        pass

    # nuevas filas: clave (fecha, fuente, producto, categoría, calibre) -> [mn, md, mx, cortes, n]
    nuevas = defaultdict(lambda: [None, [], None, None])
    for r in api:
        f, s = str(r["fecha"])[:10], r.get("fuente_id")
        raw = r.get("producto_raw") or r.get("producto_id")
        if not s or not raw:
            continue
        p, cat, cal = separa(raw, r.get("categoria"))
        fuentes[s] = r.get("fuente_nombre") or s
        alias[sin_acentos(str(raw)).lower().strip()] = [p, cat, cal]
        g = nuevas[(f, s, p, cat, cal)]
        mn, md, mx = num(r.get("precio_min")), num(r.get("precio_medio")), num(r.get("precio_max"))
        if md is not None:
            g[1].append(md)
        if mn is not None:
            g[0] = mn if g[0] is None else min(g[0], mn)
        if mx is not None:
            g[2] = mx if g[2] is None else max(g[2], mx)
    for r in web:
        p, cat, cal = separa(r["producto_raw"])
        if r.get("fuente_nombre"):
            fuentes[r["fuente_id"]] = r["fuente_nombre"]
        elif r["fuente_id"] not in fuentes:
            fuentes[r["fuente_id"]] = AD_NOMBRES.get(r["fuente_id"], r["fuente_id"])
        alias[sin_acentos(r["producto_raw"]).lower().strip()] = [p, cat, cal]
        c = r["cortes"]
        # la media que se usa en Almería: los 3 primeros cortes
        previo = nuevas.get((r["fecha"], r["fuente_id"], p, cat, cal))
        publicado = r.get("precio") or (round(sum(previo[1]) / len(previo[1]), 3) if previo and previo[1] else None)
        nuevas[(r["fecha"], r["fuente_id"], p, cat, cal)] = [min(c), [publicado or round(sum(c[:3]) / len(c[:3]), 3)], max(c), c]

    filas = {} if primera_vez else lee_historico()
    con_cortes = {k: v for k, v in filas.items() if len(v) > 7}
    if desde:   # se sustituye lo reciente por lo recién descargado
        fechas_nuevas = {k[0] for k in nuevas}
        filas = {k: v for k, v in filas.items() if not (k[0] >= desde and k[0] in fechas_nuevas)}
    for (f, s, p, cat, cal), (mn, mds, mx, cortes) in nuevas.items():
        if not mds:
            continue
        md = round(sum(mds) / len(mds), 3)
        filas[(f, s, p, cat, cal)] = [s, p, cat, cal, mn, md, mx] + ([cortes] if cortes else [])
    for k, v in con_cortes.items():   # los cortes ya guardados no se pierden
        if k not in filas or len(filas[k]) <= 7:
            filas[k] = v

    # ---- histórico por meses
    por_mes = defaultdict(lambda: defaultdict(list))
    for (f, *_), r in sorted(filas.items()):
        por_mes[f[:7]][f].append(r)
    for mes, dias in por_mes.items():
        ruta = os.path.join(HIST, mes + ".json")
        contenido = {"mes": mes, "dias": dias}
        if os.path.exists(ruta):
            with open(ruta, encoding="utf-8") as fh:
                if json.load(fh) == json.loads(json.dumps(contenido)):
                    continue
        with open(ruta, "w", encoding="utf-8") as fh:
            json.dump(contenido, fh, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(HIST, "indice.json"), "w", encoding="utf-8") as fh:
        json.dump(sorted(por_mes), fh)

    # ---- últimos días para la app (fuentes y productos como números para pesar menos)
    corte = (hoy - datetime.timedelta(days=DIAS_APP)).isoformat()
    recientes = {k: v for k, v in filas.items() if k[0] >= corte}
    prods = sorted({k[2] for k in filas})
    fids = sorted({k[1] for k in filas})
    pi, si = {p: i for i, p in enumerate(prods)}, {s: i for i, s in enumerate(fids)}
    dias = defaultdict(list)
    for (f, *_), r in sorted(recientes.items(), reverse=True):
        dias[f].append([si[r[0]], pi[r[1]]] + r[2:])
    ultimos = {
        "version": VERSION,
        "origen": "Pizarra Almería (pizarraalmeria.es) y web de Agroejido; cada cotización es de la entidad que la publica",
        "fuentes": [[s, fuentes.get(s, s)] for s in fids],
        "productos": [[p, nombre_bonito(p), familia(p)] for p in prods],
        "alias": alias,
        "meses": sorted(por_mes),
        "dias": dias,   # fila: [fuente, producto, categoría, calibre, mín, media, máx, cortes?]
    }
    ruta_u = os.path.join(DATA, "ultimos.json")
    try:
        with open(ruta_u, encoding="utf-8") as fh:
            igual = json.load(fh).get("dias") == json.loads(json.dumps(dias))
    except (OSError, ValueError):
        igual = False
    if igual:
        print("Sin cambios en los precios.")
        return 0
    ultimos["generado"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with open(ruta_u, "w", encoding="utf-8") as fh:
        json.dump(ultimos, fh, ensure_ascii=False, separators=(",", ":"))

    # ---- resumen pequeño para los avisos y el widget del móvil
    fechas = sorted({k[0] for k in recientes}, reverse=True)
    res = {"generado": ultimos["generado"], "fecha": fechas[0] if fechas else None, "productos": {}}
    if fechas:
        def valor(r):
            c = r[7] if len(r) > 7 else None
            if c:
                t = c[2:5] if len(c) >= 3 else c[-1:]
                return sum(t) / len(t)
            return r[5]

        def medias(f, por_coop=False):
            g = defaultdict(list)
            for (ff, s, p, cat, cal), r in recientes.items():
                if ff == f and cat == "1" and not cal:
                    g[(p, s) if por_coop else p].append(valor(r))
            return {k: round(sum(v) / len(v), 3) for k, v in g.items()}
        hoy_m = medias(fechas[0])
        ant = {}
        for f in fechas[1:8]:
            for p, v in medias(f).items():
                ant.setdefault(p, v)
        res["cooperativas"] = len({k[1] for k in recientes if k[0] == fechas[0]})
        hoy_c = medias(fechas[0], True)
        ant_c = {}
        for f in fechas[1:8]:
            for k, v in medias(f, True).items():
                ant_c.setdefault(k, v)
        for p, v in hoy_m.items():
            res["productos"][p] = {"n": nombre_bonito(p), "m": v, "a": ant.get(p),
                                   "c": {s: [vv, ant_c.get((pp, s))] for (pp, s), vv in hoy_c.items() if pp == p}}
    with open(os.path.join(DATA, "resumen.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))

    print(f"Guardadas {len(recientes)} cotizaciones recientes, {len(prods)} productos, "
          f"{len(fids)} pizarras, {len(por_mes)} meses de histórico.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
