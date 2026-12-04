#!/usr/bin/env python3
"""Precios semanales de la Región de Murcia para la pestaña Murcia de la app.

Fuente: "Precios y mercados: resumen semanal de precios" de la Consejería de
Agua, Agricultura, Ganadería y Pesca de la Región de Murcia (esam.carm.es).
Datos públicos de la Administración; se cita siempre la fuente.

Cada semana publican un PDF con el precio mínimo y máximo de cada producto
(en mercado de origen o en finca). Este programa:
  1. Busca los PDF en la web (lista pública de documentos de WordPress).
  2. Descarga los que aún no tiene y saca el texto con pdftotext.
  3. Guarda hortalizas y frutas en data/murcia.json.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
SALIDA = os.path.join(BASE, "data", "murcia.json")
LISTA = "https://esam.carm.es/wp-json/wp/v2/media?search=PRECIOS-CAMPO&per_page=100&orderby=date&order=desc&page={}"
UA = "pizarra-personal/2.0 (app personal de consulta)"
SECCIONES = {"HORTALIZAS": "hortalizas", "FRUTALES": "frutas"}
COLUMNAS = ["PRODUCTO", "VARIEDAD", "CATEGOR", "POSICI", "MERCADO", "UNIDAD", "MIN", "MAX"]


def pedir(url, binario=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=90) as r:
        d = r.read()
    return d if binario else json.loads(d)


def sin_acentos(t):
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")


def num(t):
    try:
        return float(t.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def lunes(anio, semana):
    return datetime.date.fromisocalendar(anio, semana, 1).isoformat()


def lee_pdf(texto):
    """Devuelve (año, semana, filas) a partir del texto con pdftotext -layout."""
    texto = unicodedata.normalize("NFC", texto.replace("\u0131\u0301", "í").replace("\u0131", "i"))
    m = re.search(r"Semana:\s*(\d+)\s+A\S{1,3}o:\s*(\d{4})", texto)
    if not m:
        return None
    semana, anio = int(m.group(1)), int(m.group(2))
    filas, seccion, cols = [], None, None
    for linea in texto.splitlines():
        limpia = linea.strip()
        if not limpia:
            continue
        if limpia.startswith("PRODUCTO ") and "MIN" in limpia:
            cols = []
            for c in COLUMNAS:
                i = linea.find(c)
                cols.append(i if i >= 0 else None)
            continue
        if re.fullmatch(r"[A-ZÁÉÍÓÚÑ ]{4,}", limpia):
            seccion = SECCIONES.get(limpia)
            cols = None
            continue
        if not seccion or not cols or None in cols:
            continue
        nums = re.findall(r"\d[\d.]*,\d+", linea)
        if len(nums) < 2:
            continue
        # cada trozo de texto se asigna a la columna cuyo comienzo esté más cerca
        partes = {}
        for t in re.finditer(r"\S+(?: \S+)*", linea[:linea.rfind(nums[-2])]):
            centro = t.start()
            col = min(range(6), key=lambda k: abs(cols[k] - centro) if cols[k] <= centro + 6 else 999)
            partes[col] = (partes.get(col, "") + " " + t.group()).strip()
        producto = partes.get(0, "")
        if not producto:
            continue
        filas.append({"seccion": seccion, "producto": producto, "variedad": partes.get(1, ""),
                      "categoria": partes.get(2, ""), "posicion": partes.get(3, ""),
                      "mercado": partes.get(4, ""), "unidad": re.sub(r"\s*\d[\d.,]*", "", partes.get(5, "")).strip(),
                      "min": num(nums[-2]), "max": num(nums[-1])})
    return anio, semana, filas


def texto_pdf(datos):
    with tempfile.TemporaryDirectory() as d:
        ruta = os.path.join(d, "p.pdf")
        with open(ruta, "wb") as fh:
            fh.write(datos)
        return subprocess.run(["pdftotext", "-layout", ruta, "-"], capture_output=True,
                              text=True, check=True).stdout


def main():
    try:
        with open(SALIDA, encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, ValueError):
        datos = {"fuente": "Región de Murcia · Consejería de Agua, Agricultura, Ganadería y Pesca "
                           "(esam.carm.es), resumen semanal de precios",
                 "semanas": {}, "procesados": []}
    hechos = set(datos.get("procesados", []))

    pdfs = []
    for pagina in range(1, 4):
        try:
            lote = pedir(LISTA.format(pagina))
        except Exception:  # noqa: BLE001
            break
        if not isinstance(lote, list) or not lote:
            break
        pdfs += [m["source_url"] for m in lote if m.get("source_url", "").lower().endswith(".pdf")]
        if len(lote) < 100:
            break

    nuevos = 0
    for url in pdfs:
        if url in hechos:
            continue
        try:
            r = lee_pdf(texto_pdf(pedir(url, binario=True)))
        except Exception as e:  # noqa: BLE001
            print(f"No se pudo leer {url}: {e}")
            continue
        hechos.add(url)
        if not r or not r[2]:
            continue
        anio, semana, filas = r
        clave = f"{anio}-W{semana:02d}"
        datos["semanas"][clave] = {"lunes": lunes(anio, semana), "url": url, "filas": [
            [f["seccion"], f["producto"], f["variedad"], f["categoria"], f["posicion"],
             f["unidad"], f["min"], f["max"]] for f in filas]}
        nuevos += 1

    datos["procesados"] = sorted(hechos)
    if not nuevos:
        print("Murcia: sin semanas nuevas.")
        return 0
    datos["generado"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    datos["semanas"] = dict(sorted(datos["semanas"].items()))
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, "w", encoding="utf-8") as fh:
        json.dump(datos, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"Murcia: {nuevos} semanas nuevas, {len(datos['semanas'])} en total.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
