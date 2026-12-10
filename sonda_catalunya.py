import io
import re

import requests
from pypdf import PdfReader

BASE = "https://www.comunidad.madrid"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}


def pagina(n, extra=""):
    r = requests.get(BASE + "/tacp/busquedaresoluciones?page=%d%s" % (n, extra), headers=H, timeout=60)
    return r.status_code, r.text


est, h = pagina(0)
print("estado:", est, "bytes:", len(h))
print("totales:", re.findall(r"\d+ registros de \d+", h)[:2])
pdfs = re.findall(r'href="([^"]+\.pdf)"', h)
print("pdfs en pagina 0:", len(pdfs), pdfs[:5])
if pdfs:
    i = h.find(pdfs[0])
    print(h[max(0, i - 2500): i + 600])

_, h1 = pagina(1)
print("pdfs en pagina 1:", re.findall(r'href="([^"]+\.pdf)"', h1)[:5])

for extra in ("&items_per_page=50", "&items_per_page=All"):
    _, hx = pagina(0, extra)
    print(extra, "->", len(re.findall(r'href="([^"]+\.pdf)"', hx)), "pdfs")

if pdfs:
    u = pdfs[0] if pdfs[0].startswith("http") else BASE + pdfs[0]
    r = requests.get(u, headers=H, timeout=60)
    print("PDF:", u, r.status_code, len(r.content), r.content[:5])
    if r.content[:5] == b"%PDF-":
        t = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
        print("caracteres extraidos:", len(t))
        print(t[:500])
