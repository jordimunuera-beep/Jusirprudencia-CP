import html
import os
import re
import time
from datetime import date
from urllib.parse import urljoin
import psycopg
import requests

BASE = "https://contractacio.gencat.cat"
RUTA = BASE + "/ca/contacte/tccsp/resolucions-tccsp/{y}/"
HEADERS = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "TCCSP Cataluña"
MESES = {"gener": 1, "febrer": 2, "març": 3, "abril": 4, "maig": 5, "juny": 6,
         "juliol": 7, "agost": 8, "setembre": 9, "octubre": 10,
         "novembre": 11, "desembre": 12}


def limpiar(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t or ""))
    return re.sub(r"\s+", " ", t).strip()


def pedir(url):
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    time.sleep(0.5)
    return r.text


def fecha_de(titulo, anio):
    m = re.search(r"(\d{1,2})\s+d(?:e\s+|['’])([a-zç]+)(?:\s+de\s+(\d{4}))?", titulo.lower())
    if not m or m.group(2) not in MESES:
        return None
    a = int(m.group(3)) if m.group(3) else anio
    try:
        return date(a, MESES[m.group(2)], int(m.group(1)))
    except ValueError:
        return None


def numero_de(titulo):
    t = titulo.lower()
    m = re.search(r"(\d+/\d{4})", titulo)
    if t.startswith("dilig") or not m or "rectific" in t or "aclariment" in t:
        return titulo
    return m.group(1)


def fila(titulo, enlace, desc, y):
    tipo = "Diligencia" if titulo.lower().startswith("dilig") else "Resolución administrativa"
    return (ORGANO, numero_de(titulo), fecha_de(titulo, y), tipo,
            "Resolución administrativa", desc, enlace, y)


def paginas(y):
    primera = RUTA.format(y=y)
    h = pedir(primera)
    m = re.findall(r"index\.html\?(page[\w-]+)=(\d+)", h)
    yield h
    if not m:
        return
    param = m[0][0]
    ultima = max(int(n) for _, n in m)
    for n in range(2, ultima + 1):
        yield pedir(primera + "index.html?%s=%d&googleoff=1" % (param, n))


def filas_de(h, y):
    salida = []
    for bloque in h.split('<li class="destacat_noticies')[1:]:
        a = re.search(r'href="([^"]+\.pdf)"', bloque)
        t = re.search(r'title="([^"]+)"', bloque)
        if not a or not t:
            continue
        titulo = html.unescape(t.group(1)).strip()
        d = re.search(r'<div class="descripcio">(.*?)</div>', bloque, re.S)
        salida.append(fila(titulo, urljoin(BASE, html.unescape(a.group(1))),
                           limpiar(d.group(1)) if d else None, y))
    return salida


def filas_legacy(h, y):
    salida = []
    anclas = list(re.finditer(
        r'<a[^>]*href="([^"]+\.pdf)"[^>]*>\s*<span class="list-group-item-wrapper-content">(.*?)</span>',
        h, re.S))
    for k, m in enumerate(anclas):
        fin = anclas[k + 1].start() if k + 1 < len(anclas) else len(h)
        d = re.search(r'<div\s+class="descEnllac"[^>]*>(.*?)</div>', h[m.end():fin], re.S)
        salida.append(fila(limpiar(m.group(2)), urljoin(BASE, html.unescape(m.group(1))),
                           limpiar(d.group(1)) if d else None, y))
    return salida


def main():
    todas = []
    for y in range(2012, 2027):
        n = 0
        for h in paginas(y):
            f = filas_de(h, y) or filas_legacy(h, y)
            n += len(f)
            todas.extend(f)
        print("Año", y, "->", n)
    vistos = {}
    for f in todas:
        vistos[(f[1], f[7])] = f
    todas = list(vistos.values())
    nuevas = 0
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        with con.cursor() as cur:
            for o, num, fe, tipo, valor, mat, enl, anio in todas:
                cur.execute(
                    "UPDATE resoluciones SET fecha=%s, materia=%s, enlace=%s, anio=%s, tipo=%s "
                    "WHERE organo=%s AND numero=%s",
                    (fe, mat, enl, anio, tipo, o, num))
                if cur.rowcount == 0:
                    cur.execute(
                        "INSERT INTO resoluciones (organo, numero, fecha, tipo, valor, materia, enlace, anio) "
                        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                        (o, num, fe, tipo, valor, mat, enl, anio))
                    nuevas += 1
        con.commit()
    print("Resoluciones leidas:", len(todas), "| nuevas:", nuevas)
    print("Sin fecha:", sum(1 for f in todas if f[2] is None))
    print("Diligencias:", sum(1 for f in todas if f[3] == "Diligencia"))


main()
