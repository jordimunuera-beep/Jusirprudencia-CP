import html as ihtml
import os
import re
import sys
import time
from datetime import datetime
from urllib.parse import quote, urljoin

import requests
import urllib3

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
print("inicio", flush=True)

BASE = "https://www.cccyl.es"
RAIZ = BASE + "/es/tribunal-administrativo-recursos-contractuales-castilla-leo/resoluciones/resoluciones-ano-"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "TARC Castilla y Leon"
ANIOS = range(2012, 2027)
DSN = os.environ["DATABASE_URL_RESOLUCIONES"]


def get(url):
    for intento in range(5):
        try:
            r = requests.get(url, headers=H, timeout=60, verify=False)
            if r.status_code == 200:
                return r.text
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 + intento * 4)
    return None


def limpio(s):
    s = re.sub(r"<script.*?</script>|<style.*?</style>", " ", s or "", flags=re.S)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", ihtml.unescape(s)).replace("\xa0", " ").strip()


def numero_de(titulo, href):
    m = re.search(r"(\d+)/(\d{4})", titulo) or re.search(r"resolucion-(\d+)-(\d{4})", href, re.I)
    if not m:
        return None
    return "%03d/%s" % (int(m.group(1)), m.group(2))


def parse_listado(h):
    items = []
    for ch in h.split('<li class="cmContentItem')[1:]:
        ml = re.search(r'<a href="([^"]+)"[^>]*class="cmContentLink"[^>]*>\s*<span class="contentName">([^<]+)</span>', ch)
        if not ml:
            continue
        mp = re.search(r'<p class="cmParagraph[^"]*">(.*?)</p>', ch, re.S)
        md = re.search(r'<a[^>]+class="pdfSmall"[^>]+href="([^"]+)"', ch)
        pdf = quote(urljoin(BASE, ihtml.unescape(md.group(1))), safe="/%:?=&~") if md else None
        items.append({
            "href": ml.group(1),
            "titulo": limpio(ml.group(2)),
            "materia": limpio(mp.group(1)) if mp else None,
            "enlace": pdf,
        })
    return items


conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute(
    "select column_name, is_nullable, column_default, is_generated "
    "from information_schema.columns where table_schema='public' and table_name='resoluciones' "
    "order by ordinal_position"
)
cols = cur.fetchall()
nombres = [c[0] for c in cols]
col_enlace = next((c for c in ("url", "enlace", "url_pdf", "enlace_pdf", "link", "url_documento") if c in nombres), None)
if col_enlace is None:
    print("No encuentro la columna del enlace; dime cual es.")
    sys.exit(1)
conocidas = {"id", "organo", "numero", "fecha", "materia", "idioma", "anio", col_enlace}
obligatorias = [c[0] for c in cols if c[1] == "NO" and c[2] is None and c[3] != "ALWAYS" and c[0] not in conocidas]
if obligatorias:
    print("Columnas obligatorias sin valor:", obligatorias)
    sys.exit(1)

cur.execute("select numero, %s from resoluciones where organo = %%s" % col_enlace, (ORGANO,))
existentes = {r[0]: r[1] for r in cur.fetchall()}
conn.close()
print("ya existentes:", len(existentes), flush=True)

sql = "insert into resoluciones (organo, numero, fecha, materia, %s, anio) values (%%s, %%s, %%s, %%s, %%s, %%s)" % col_enlace


def guardar(filas):
    c = pg.connect(DSN)
    k = c.cursor()
    k.executemany(sql, filas)
    c.commit()
    c.close()


leidos = nuevas = sin_fecha = sin_pdf = sin_numero = 0
pendientes = []

for y in ANIOS:
    vistos = {}
    declarado = None
    off = 0
    while off < 3000:
        url = RAIZ + str(y) + ("" if off == 0 else ".nodos,%d,10" % off)
        h = get(url)
        if h is None:
            break
        if off == 0:
            md = re.search(r"(\d+)\s+resultados", h)
            declarado = int(md.group(1)) if md else None
        nuevos = [it for it in parse_listado(h) if it["href"] not in vistos]
        if not nuevos:
            break
        for it in nuevos:
            vistos[it["href"]] = it
        off += 10
        time.sleep(0.3)
    print("anio %d | visibles %d | declarados %s" % (y, len(vistos), declarado), flush=True)

    for it in vistos.values():
        leidos += 1
        num = numero_de(it["titulo"], it["href"])
        if num is None:
            sin_numero += 1
            print("sin numero:", it["titulo"], it["href"], flush=True)
            continue
        if it["enlace"] is None:
            sin_pdf += 1
        if num in existentes:
            if existentes[num] != it["enlace"]:
                print("repetido con otro pdf:", num, "|", it["enlace"], flush=True)
            continue
        existentes[num] = it["enlace"]
        hd = get(urljoin(BASE, it["href"]))
        fecha = None
        if hd:
            mf = re.search(r"Fecha de resoluci[oó]n:\s*(\d{1,2}/\d{1,2}/\d{4})", limpio(hd))
            if mf:
                fecha = datetime.strptime(mf.group(1), "%d/%m/%Y").date()
        if fecha is None:
            sin_fecha += 1
        anio = fecha.year if fecha else int(num.split("/")[1])
        pendientes.append((ORGANO, num, fecha, it["materia"], it["enlace"], anio))
        if len(pendientes) >= 50:
            guardar(pendientes)
            nuevas += len(pendientes)
            pendientes = []
        time.sleep(0.3)

if pendientes:
    guardar(pendientes)
    nuevas += len(pendientes)

print("Leidos: %d | nuevos: %d | sin fecha: %d | sin pdf: %d | sin numero: %d" % (leidos, nuevas, sin_fecha, sin_pdf, sin_numero), flush=True)
conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute("select anio, count(*) from resoluciones where organo=%s group by 1 order by 1", (ORGANO,))
print("por anio:", cur.fetchall())
conn.close()
