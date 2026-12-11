import io
import re
import time
from urllib.parse import urljoin

import requests
import urllib3
from pypdf import PdfReader

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
BASE = "https://www.cccyl.es/es/tribunal-administrativo-recursos-contractuales-castilla-leo/resoluciones/resoluciones-ano-"


def get(url):
    try:
        return requests.get(url, headers=H, timeout=60, verify=False)
    except Exception as e:
        print("  error:", e)
        return None


def hrefs(html):
    return re.findall(r'href=["\']([^"\']+)["\']', html)


def analizar(url, etiqueta):
    r = get(url)
    if r is None:
        return None, []
    html = r.text
    print(etiqueta, "| status", r.status_code, "| chars", len(html))
    print("  resultados:", re.findall(r"(\d+)\s+resultados", html)[:3])
    nums = set(re.findall(r"Resoluci[oó]n\s+(\d+)/(\d{4})", html))
    print("  resoluciones distintas en HTML:", len(nums))
    ifr = re.findall(r'<i?frame[^>]+src=["\']([^"\']+)', html, flags=re.I)
    print("  iframes:", ifr[:5])
    hs = hrefs(html)
    desc = [h for h in hs if re.search(r"pdf|descarg|download|file|document|/c/|archivo", h, re.I)]
    print("  enlaces tipo descarga:", len(desc))
    for h in desc[:5]:
        print("    ", urljoin(url, h))
    pag = [h for h in hs if re.search(r"pagin|page|[?&]p=|start|offset|siguiente", h, re.I)]
    print("  enlaces paginacion:", len(pag), [urljoin(url, h) for h in pag[:5]])
    m = re.search(r"Resoluci[oó]n\s+\d+/\d{4}", html)
    if m:
        print("  --- HTML alrededor de la primera resolucion ---")
        print(html[max(0, m.start() - 300): m.start() + 700].replace("\n", " "))
    return html, [urljoin(url, h) for h in desc]


print("=== PAGINA 2025 ===")
html, desc = analizar(BASE + "2025", "2025")
frames = re.findall(r'<i?frame[^>]+src=["\']([^"\']+)', html or "", flags=re.I)
desc_total = list(desc)
for f in frames[:2]:
    print("=== MARCO ===", urljoin(BASE + "2025", f))
    h2, d2 = analizar(urljoin(BASE + "2025", f), "marco")
    desc_total += d2

print("=== PRUEBA DE DESCARGA ===")
for u in desc_total[:3]:
    r = get(u)
    if r is None:
        continue
    es = r.content[:5] == b"%PDF-"
    n = 0
    if es:
        try:
            n = len("".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages))
        except Exception as e:
            print("  error pdf:", e)
    print(u, "| status", r.status_code, "| pdf", es, "|", len(r.content), "bytes |", n, "caracteres")

print("=== COBERTURA POR ANIO ===")
total = 0
for y in range(2012, 2027):
    r = get(BASE + str(y))
    if r is None or r.status_code != 200:
        print(y, "status", None if r is None else r.status_code)
        continue
    res = re.findall(r"(\d+)\s+resultados", r.text)
    vis = len(set(re.findall(r"Resoluci[oó]n\s+(\d+)/%d" % y, r.text)))
    print(y, "| resultados declarados:", res[:1], "| visibles:", vis)
    if res:
        total += int(res[0])
    time.sleep(0.5)
print("total declarado:", total)
