import io
import logging
import os
import re
import time

import requests
import urllib3
from pypdf import PdfReader

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
logging.getLogger("pypdf").setLevel(logging.ERROR)

H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "OARC Euskadi"
DSN = os.environ["DATABASE_URL_RESOLUCIONES"]
MAX_FILAS = 2800
TIEMPO_MAX = 6600
LOTE = 25

print("inicio", flush=True)


def descargar(url):
    for i in range(4):
        try:
            r = requests.get(url, headers=H, timeout=90, verify=False)
            if r.status_code == 200 and r.content[:5] == b"%PDF-":
                return r.content
        except requests.RequestException:
            pass
        time.sleep(2 + i * 3)
    return None


def extraer(datos):
    try:
        rd = PdfReader(io.BytesIO(datos))
        t = "\n".join((p.extract_text() or "") for p in rd.pages)
    except Exception:
        return None
    t = t.replace("\x00", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t
    
def limpio(t):
    t = t.encode("utf-8", "ignore").decode("utf-8")
    return t.replace("\x00", "")

def guardar(lote):
    c = pg.connect(DSN)
    k = c.cursor()
    lote = [(limpio(t), i) for t, i in lote]
    k.executemany("update resoluciones set texto = %s where id = %s", lote)
    c.commit()
    c.close()


t0 = time.time()
conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute("select count(*) from resoluciones where organo = %s and texto is null", (ORGANO,))
total_pend = cur.fetchone()[0]
cur.execute(
    "select id, enlace from resoluciones where organo = %s and texto is null and enlace is not null "
    "order by fecha desc nulls last limit %s",
    (ORGANO, MAX_FILAS),
)
pend = cur.fetchall()
conn.close()
print("pendientes totales:", total_pend, "| en esta tanda:", len(pend), flush=True)

lote = []
procesadas = fallos = vacios = 0
for idx, (rid, url) in enumerate(pend, 1):
    if time.time() - t0 > TIEMPO_MAX:
        print("tiempo maximo alcanzado", flush=True)
        break
    datos = descargar(url)
    if datos is None:
        fallos += 1
        print("fallo descarga:", url, flush=True)
        continue
    t = extraer(datos)
    if t is None or len(t) < 50:
        vacios += 1
        t = ""
    lote.append((t, rid))
    procesadas += 1
    if len(lote) >= LOTE:
        guardar(lote)
        lote = []
    if idx % 100 == 0:
        print("%d/%d | %.0f min" % (idx, len(pend), (time.time() - t0) / 60), flush=True)
    time.sleep(0.3)

if lote:
    guardar(lote)

conn = pg.connect(DSN)
cur = conn.cursor()
cur.execute("select count(*) from resoluciones where organo = %s and texto is null", (ORGANO,))
quedan = cur.fetchone()[0]
conn.close()
print("Procesadas: %d | fallos de descarga: %d | sin texto: %d | quedan sin texto: %d" % (procesadas, fallos, vacios, quedan), flush=True)
