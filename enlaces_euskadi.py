import html as ihtml
import os
import re
import time
from urllib.parse import quote, urljoin

import requests
import urllib3

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
BASE = "https://www.contratacion.euskadi.eus"
ORGANO = "OARC Euskadi"
DSN = os.environ["DATABASE_URL_RESOLUCIONES"]

print("inicio", flush=True)


def get(url):
    for intento in range(3):
        try:
            r = requests.get(url, headers=H, timeout=60, verify=False)
            if r.status_code == 200:
                return r
            if r.status_code == 404:
                return None
        except requests.RequestException:
            pass
        time.sleep(1 + intento * 2)
    return None


conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute(
    "select id, numero from resoluciones where organo = %s and enlace is not null "
    "and enlace not like %s order by id",
    (ORGANO, "%/contenidos/%"),
)
pend = cur.fetchall()
conn.close()
print("enlaces a reparar:", len(pend), flush=True)

arreglados = fallos = 0
for i, (rid, numero) in enumerate(pend, 1):
    n, y = numero.split("/")
    detalle = "%s/webkpe00-kpesimpc/es/contenidos/resolucion_oarc/%d_%s/es_def/index.shtml" % (BASE, int(n), y)
    rd = get(detalle)
    pdfs = re.findall(r'href=["\']([^"\']+\.pdf)["\']', rd.text, re.I) if rd else []
    nuevo = None
    for h in pdfs:
        cand = quote(urljoin(detalle, ihtml.unescape(h)), safe="/%:?=&~")
        rp = get(cand)
        if rp is not None and rp.content[:5] == b"%PDF-":
            nuevo = cand
            break
    if nuevo is None:
        fallos += 1
        print("sin enlace valido:", numero, detalle, flush=True)
        continue
    c = pg.connect(DSN)
    k = c.cursor()
    k.execute("update resoluciones set enlace = %s where id = %s", (nuevo, rid))
    c.commit()
    c.close()
    arreglados += 1
    if i % 50 == 0:
        print("%d/%d" % (i, len(pend)), flush=True)
    time.sleep(0.3)

print("Arreglados: %d | sin enlace valido: %d" % (arreglados, fallos), flush=True)
