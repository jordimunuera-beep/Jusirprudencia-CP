import io
import re
import time

import requests
from pypdf import PdfReader

BASE = "https://www.comunidad.madrid"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
PAGINAS = [3, 150, 300, 450, 600, 750, 900, 1050, 1200]


def pagina(n):
    r = requests.get(BASE + "/tacp/busquedaresoluciones?page=%d" % n, headers=H, timeout=60)
    return r.text


def enlaces(h):
    return re.findall(r'<a href="(/tacp/file/\d+/download\?token=[^"]+)"[^>]*>([^<]+)</a>', h)


a = enlaces(pagina(300))
time.sleep(5)
b = enlaces(pagina(300))
print("token estable entre dos lecturas:", a == b)

filas = []
for n in PAGINAS:
    for href, nombre in enlaces(pagina(n))[:2]:
        t0 = time.time()
        r = requests.get(BASE + href, headers=H, timeout=90)
        ok = r.content[:5] == b"%PDF-"
        chars = paginas = 0
        if ok:
            try:
                rd = PdfReader(io.BytesIO(r.content))
                paginas = len(rd.pages)
                chars = sum(len(p.extract_text() or "") for p in rd.pages)
            except Exception as e:
                print("error leyendo", nombre, e)
        filas.append((n, nombre, len(r.content), ok, paginas, chars))
        print("pag %4d | %-55s | %7d bytes | pdf=%s | %3d pag | %7d caracteres | %.1fs" % (n, nombre[:55], len(r.content), ok, paginas, chars, time.time() - t0))
        time.sleep(0.5)

v = [f for f in filas if f[3]]
if v:
    con_texto = [f for f in v if f[5] > 1000]
    print("pdfs validos: %d de %d | con texto (>1000 car): %d" % (len(v), len(filas), len(con_texto)))
    print("media caracteres: %d | media bytes pdf: %d" % (sum(f[5] for f in v) / len(v), sum(f[2] for f in v) / len(v)))
    print("estimacion texto para 6030 filas: %.0f MB" % (sum(f[5] for f in v) / len(v) * 6030 / 1e6))
