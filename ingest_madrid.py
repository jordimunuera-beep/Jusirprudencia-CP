import html
import math
import os
import re
import sys
import time
from datetime import datetime

import requests

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

BASE = "https://www.comunidad.madrid"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "TACP Madrid"
POR_PAGINA = 5


def get(n):
    for intento in range(6):
        try:
            r = requests.get(BASE + "/tacp/busquedaresoluciones?page=%d" % n, headers=H, timeout=60)
            if r.status_code == 200:
                return r.text
        except requests.RequestException:
            pass
        time.sleep(3 + intento * 5)
    return None


def limpio(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def numero_norm(raw, fichero):
    m = re.search(r"resoluci[oó]n[_\- ]*(\d{1,4})[_\-](\d{4})", fichero or "", re.I)
    if m:
        return "%03d/%s" % (int(m.group(1)), m.group(2))
    return raw.strip()


def parse(h):
    filas = []
    for li in re.findall(r'<li class="views-row.*?</li>', h, re.S):
        mn = re.search(r'field-numero-de-resolucion.*?<a href="[^"]+">([^<]+)</a>', li, re.S)
        if not mn:
            continue
        mf = re.search(r'date-display-single"[^>]*>(\d{2}/\d{2}/\d{4})<', li)
        mb = re.search(r'views-field-body"><span class="field-content">(.*?)</span>\s*</div>', li, re.S)
        md = re.search(r'field-documento.*?<a href="([^"]+)"[^>]*>([^<]+)</a>', li, re.S)
        raw = limpio(mn.group(1))
        fichero = md.group(2).strip() if md else None
        fecha = datetime.strptime(mf.group(1), "%d/%m/%Y").date() if mf else None
        filas.append({
            "raw": raw,
            "numero": numero_norm(raw, fichero),
            "fecha": fecha,
            "materia": limpio(mb.group(1)) if mb else None,
            "enlace": (BASE + md.group(1)) if md else None,
        })
    return filas


conn = pg.connect(os.environ["DATABASE_URL_RESOLUCIONES"])
cur = conn.cursor()
cur.execute("select numero, %s from resoluciones where organo = %%s" % col_enlace, (ORGANO,))
existentes = {r[0]: r[1] for r in cur.fetchall()}
cols = cur.fetchall()
nombres = [c[0] for c in cols]
col_enlace = next((c for c in ("url", "enlace", "url_pdf", "enlace_pdf", "link", "url_documento") if c in nombres), None)
print("columnas:", nombres)
if col_enlace is None:
    print("No encuentro la columna del enlace; dime cual es.")
    sys.exit(1)
conocidas = {"id", "organo", "numero", "fecha", "materia", "idioma", col_enlace}
obligatorias = [c[0] for c in cols if c[1] == "NO" and c[2] is None and c[3] != "ALWAYS" and c[0] not in conocidas]
if obligatorias:
    print("Columnas obligatorias sin valor:", obligatorias)
    sys.exit(1)

cur.execute("select numero from resoluciones where organo = %s", (ORGANO,))
existentes = {r[0] for r in cur.fetchall()}
print("ya existentes:", len(existentes))

h0 = get(0)
total = int(re.search(r"registros de (\d+)", h0).group(1))
paginas = math.ceil(total / POR_PAGINA)
print("total declarado:", total, "paginas:", paginas)

leidos = nuevas = sin_fecha = sin_pdf = corregidos = 0
vistos = set()
pendientes = []
sql = "insert into resoluciones (organo, numero, fecha, materia, %s, anio) values (%%s, %%s, %%s, %%s, %%s, %%s)" % col_enlace
try:
    conn.close()
except Exception:
    pass


def guardar(filas):
    c = pg.connect(os.environ["DATABASE_URL_RESOLUCIONES"])
    k = c.cursor()
    k.executemany(sql, filas)
    c.commit()
    c.close()


for n in range(paginas):
    h = h0 if n == 0 else get(n)
    if h is None:
        print("fallo en pagina", n)
        continue
    for f in parse(h):
        leidos += 1
        if f["numero"] != f["raw"]:
            corregidos += 1
        if f["fecha"] is None:
            sin_fecha += 1
        if f["enlace"] is None:
            sin_pdf += 1
        if f["numero"] in existentes:
            if existentes[f["numero"]] != f["enlace"]:
                print("repetido con otro pdf:", f["numero"], "| listado:", f["raw"], "|", f["fecha"], "|", f["enlace"])
            continue
        existentes[f["numero"]] = f["enlace"]
        anio = f["fecha"].year if f["fecha"] else None
        pendientes.append((ORGANO, f["numero"], f["fecha"], f["materia"], f["enlace"], anio))
    if len(pendientes) >= 50:
        guardar(pendientes)
        nuevas += len(pendientes)
        pendientes = []
    time.sleep(0.3)

if pendientes:
    guardar(pendientes)
    nuevas += len(pendientes)

print("Leidos: %d | nuevos: %d | sin fecha: %d | sin pdf: %d | numero corregido: %d" % (leidos, nuevas, sin_fecha, sin_pdf, corregidos))
conn = pg.connect(os.environ["DATABASE_URL_RESOLUCIONES"])
cur = conn.cursor()
cur.execute(
    "select anio, count(*) from resoluciones where organo=%s group by 1 order by 1",
    (ORGANO,),
)
print("por anio:", cur.fetchall())
conn.close()
