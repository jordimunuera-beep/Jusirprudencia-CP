import html as ihtml
import os
import re
import sys
import time
from datetime import datetime
from urllib.parse import quote

import requests
import urllib3

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
print("inicio", flush=True)

JS = "https://opendata.euskadi.eus/contenidos/ds_juridicos/resoluciones_oarc/opendata/documentacion.json"
BASE = "https://www.contratacion.euskadi.eus"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "OARC Euskadi"
DSN = os.environ["DATABASE_URL_RESOLUCIONES"]


def get(url):
    for intento in range(5):
        try:
            r = requests.get(url, headers=H, timeout=90, verify=False)
            if r.status_code == 200:
                return r.content
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(2 + intento * 4)
    return None


def limpio(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", ihtml.unescape(s)).replace("\xa0", " ").strip()


def slug_de(u):
    m = re.search(r"resolucion_oarc/([^/]+)/", u or "")
    return m.group(1) if m else None


def numero_de(slug):
    m = re.fullmatch(r"(\d+)_(\d{4})", slug or "")
    if m:
        return "%03d/%s" % (int(m.group(1)), m.group(2))
    m = re.search(r"(\d{4})_(\d+)", slug or "")
    if m:
        return "%03d/%s" % (int(m.group(2)), m.group(1))
    return None


def parse_fecha(s):
    try:
        f = datetime.strptime((s or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None
    return f if 2011 <= f.year <= 2026 else None


def datos_xml(contenido):
    t = contenido.decode("latin-1")
    urls = re.findall(r"<url><!\[CDATA\[(.*?)\]\]></url>", t, re.S)
    pdf = next((u for u in urls if ".pdf" in u.lower()), urls[0] if urls else None)
    mr = re.search(r"<resume><!\[CDATA\[(.*?)\]\]></resume>", t, re.S)
    enlace = BASE + quote(pdf, safe="/%") if pdf else None
    return enlace, limpio(mr.group(1)) if mr else None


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

cur.execute("select numero from resoluciones where organo = %s", (ORGANO,))
existentes = {r[0] for r in cur.fetchall()}
conn.close()
print("ya existentes:", len(existentes), flush=True)

sql = "insert into resoluciones (organo, numero, fecha, materia, %s, anio) values (%%s, %%s, %%s, %%s, %%s, %%s)" % col_enlace


def guardar(filas):
    c = pg.connect(DSN)
    k = c.cursor()
    k.executemany(sql, filas)
    c.commit()
    c.close()


import json

regs = json.loads(get(JS).decode("utf-8-sig"))
print("registros en el JSON:", len(regs), flush=True)

leidos = nuevas = sin_fecha = sin_pdf = sin_numero = repetidos = 0
pendientes = []
for r in regs:
    leidos += 1
    slug = slug_de(r.get("physicalUrl"))
    num = numero_de(slug)
    if num is None:
        sin_numero += 1
        print("sin numero:", slug, flush=True)
        continue
    if num in existentes:
        repetidos += 1
        print("repetido:", num, "|", slug, flush=True)
        continue
    existentes.add(num)
    fecha = parse_fecha(r.get("legalDocResolutionDate"))
    if fecha is None:
        sin_fecha += 1
    enlace = resumen = None
    cx = get(r["dataXML"]) if r.get("dataXML") else None
    if cx:
        enlace, resumen = datos_xml(cx)
    if enlace is None:
        sin_pdf += 1
    resumen = resumen or limpio(r.get("documentDescription"))
    titulo = limpio(r.get("legalDocTitle") or r.get("documentName"))
    materia = " | ".join(x for x in (resumen, titulo) if x) or None
    anio = fecha.year if fecha else int(num.split("/")[1])
    pendientes.append((ORGANO, num, fecha, materia, enlace, anio))
    if len(pendientes) >= 50:
        guardar(pendientes)
        nuevas += len(pendientes)
        pendientes = []
        print("guardadas", nuevas, flush=True)
    time.sleep(0.3)

if pendientes:
    guardar(pendientes)
    nuevas += len(pendientes)

print("Leidos: %d | nuevos: %d | sin fecha: %d | sin pdf: %d | sin numero: %d | repetidos: %d" % (leidos, nuevas, sin_fecha, sin_pdf, sin_numero, repetidos), flush=True)
conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute("select anio, count(*) from resoluciones where organo=%s group by 1 order by 1", (ORGANO,))
print("por anio:", cur.fetchall())
conn.close()
