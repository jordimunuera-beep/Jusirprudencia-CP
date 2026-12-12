import io
import json
import re
from collections import Counter
from urllib.parse import urljoin

import requests
import urllib3
from pypdf import PdfReader

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
JS = "https://opendata.euskadi.eus/contenidos/ds_juridicos/resoluciones_oarc/opendata/documentacion.json"


def get(url):
    try:
        return requests.get(url, headers=H, timeout=90, verify=False)
    except Exception as e:
        print("  error:", e)
        return None


regs = json.loads(get(JS).content.decode("utf-8-sig"))
print("registros:", len(regs))


def slug(u):
    m = re.search(r"resolucion_oarc/([^/]+)/", u or "")
    return m.group(1) if m else None


slugs = [slug(r["physicalUrl"]) for r in regs]
patron = Counter(re.sub(r"\d", "N", s or "None") for s in slugs)
print("=== PATRONES DE SLUG ===")
for p, n in patron.most_common(12):
    print(n, p)
print("repetidos:", sum(1 for s, n in Counter(slugs).items() if n > 1))
anios = Counter((r["legalDocResolutionDate"] or "")[-4:] for r in regs)
print("=== POR ANIO (fecha resolucion) ===", sorted(anios.items()))
print("sin descripcion:", sum(1 for r in regs if not r["documentDescription"]), "| sin contratante:", sum(1 for r in regs if not r["contractingAuthority"]))
print("rutas es_def/eu_def:", Counter(("es_def" if "/es_def/" in r["physicalUrl"] else "otro") for r in regs))

r0 = regs[0]
print("=== dataXML completo ===")
print(get(r0["dataXML"]).content.decode("utf-8", errors="replace")[:3500])
print("=== idxContent (primeros 2500) ===")
print(get(r0["metadataXML"]).content.decode("utf-8", errors="replace")[:2500])

print("=== ENLACES EN LA PAGINA DE DETALLE ===")
d = get(r0["physicalUrl"])
hs = sorted(set(urljoin(r0["physicalUrl"], h) for h in re.findall(r'href=["\']([^"\']+)["\']', d.text)
                if re.search(r"pdf|doc|descarg|download|\.xml|r01|data|file", h, re.I)))
for h in hs[:30]:
    print(h)
for h in [h for h in hs if re.search(r"\.pdf|pdf", h, re.I)][:3]:
    rr = get(h)
    if rr is None:
        continue
    es = rr.content[:5] == b"%PDF-"
    n = 0
    if es:
        try:
            n = len("".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(rr.content)).pages))
        except Exception as e:
            print("  error pdf:", e)
    print("PDF", h, "| status", rr.status_code, "| pdf", es, "|", len(rr.content), "bytes |", n, "caracteres")
