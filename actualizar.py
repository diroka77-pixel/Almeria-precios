#!/usr/bin/env python3
"""Descarga las cotizaciones diarias de las alhóndigas de Almería desde la API
pública de Pizarra Almería (pizarraalmeria.es) y las guarda en data/precios.json.

Lo ejecuta GitHub Actions cada 15 minutos en horario de subasta.
Datos: cada cotización es de la entidad que la publicó (CASI, Agroponiente...),
recogida y servida por Pizarra Almería.
"""
import datetime
import json
import os
import sys
import urllib.request
from collections import Counter

API = "https://pizarraalmeria.es/api/precios"
DIAS = 45          # cuántos días de histórico guardar
POR_PAGINA = 5000
MAX_PAGINAS = 20
SALIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "precios.json")


def pedir(offset):
    url = (f"{API}?naturaleza=cotizacion&orden=desc"
           f"&limite={POR_PAGINA}&offset={offset}")
    req = urllib.request.Request(url, headers={
        "User-Agent": "pizarra-personal/1.0 (uso personal)",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.load(r)


def filas_de(resp):
    """La API devuelve un objeto con metadatos y una lista de filas."""
    if isinstance(resp, list):
        return resp
    for k in ("datos", "data", "filas", "resultados", "registros", "precios", "items"):
        if isinstance(resp.get(k), list):
            return resp[k]
    for v in resp.values():
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return v
    return []


def num(v):
    try:
        return None if v in (None, "", "null") else round(float(v), 3)
    except (TypeError, ValueError):
        return None


def main():
    corte = (datetime.date.today() - datetime.timedelta(days=DIAS)).isoformat()
    filas, fuentes, nombres = [], {}, {}
    offset = 0
    for _ in range(MAX_PAGINAS):
        resp = pedir(offset)
        pagina = filas_de(resp)
        if not pagina:
            break
        viejo = False
        for r in pagina:
            f = str(r.get("fecha", ""))[:10]
            if not f or f < corte:
                viejo = True
                continue
            s, p = r.get("fuente_id"), r.get("producto_id")
            if not s or not p:
                continue
            fuentes[s] = r.get("fuente_nombre") or s
            nombres.setdefault(p, Counter())[r.get("producto_raw") or p] += 1
            filas.append([f, s, p, num(r.get("precio_min")),
                          num(r.get("precio_medio")), num(r.get("precio_max"))])
        mas = resp.get("has_more") if isinstance(resp, dict) else False
        if viejo or not mas:
            break
        offset += len(pagina)

    if not filas:
        print("AVISO: la API no devolvió datos; se mantiene el archivo anterior.")
        return 0

    filas.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
    productos = {p: c.most_common(1)[0][0] for p, c in nombres.items()}

    try:
        with open(SALIDA, encoding="utf-8") as fh:
            anterior = json.load(fh)
        if anterior.get("filas") == filas:
            print("Sin cambios en los precios.")
            return 0
    except (OSError, ValueError):
        pass

    datos = {
        "generado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "origen": "Pizarra Almería (pizarraalmeria.es), cotizaciones publicadas por cada entidad",
        "fuentes": fuentes,
        "productos": productos,
        "filas": filas,  # [fecha, fuente, producto, mínimo, medio, máximo] en €/kg
    }
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"Guardadas {len(filas)} cotizaciones de {len(fuentes)} pizarras "
          f"(última fecha {filas[0][0]}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
