import os
import re
import time
import html as ihtml
from datetime import datetime

import requests
import urllib3

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
print("inicio", flush=True)

H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "TARC Castilla y Leon"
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


def guardar(lote):
    c = pg.connect(DSN)
    k = c.cursor()
    k.executemany("update resoluciones set fecha = %s, anio = %s where id = %s", lote)
    c.commit()
    c.close()


conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute(
    "select id, enlace from resoluciones where organo = %s and fecha is null and enlace is not null order by id",
    (ORGANO,),
)
pend = cur.fetchall()
conn.close()
print("filas sin fecha con enlace:", len(pend), flush=True)

lote = []
hechas = sin = 0
for i, (rid, enlace) in enumerate(pend, 1):
    detalle = enlace.split(".ficheros")[0]
    h = get(detalle)
    m = re.search(r"Fecha de resoluci[oó]n:\s*(\d{1,2}/\d{1,2}/\d{4})", limpio(h)) if h else None
    if m:
        f = datetime.strptime(m.group(1), "%d/%m/%Y").date()
        lote.append((f, f.year, rid))
        hechas += 1
    else:
        sin += 1
        print("sin fecha:", detalle, flush=True)
    if len(lote) >= 50:
        guardar(lote)
        lote = []
    if i % 100 == 0:
        print("%d/%d" % (i, len(pend)), flush=True)
    time.sleep(0.3)

if lote:
    guardar(lote)
print("Fechas rellenadas: %d | siguen sin fecha: %d" % (hechas, sin), flush=True)
