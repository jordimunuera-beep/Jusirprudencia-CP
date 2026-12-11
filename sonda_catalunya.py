import re
from urllib.parse import urljoin

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
RAIZ = "https://www.cccyl.es/es/tribunal-administrativo-recursos-contractuales-castilla-leo/resoluciones/resoluciones-ano-"


def get(url):
    try:
        return requests.get(url, headers=H, timeout=60, verify=False)
    except Exception as e:
        print("  error:", e)
        return None


def nums(html, y):
    return sorted(set(int(n) for n in re.findall(r"Resoluci[oó]n\s+(\d+)/%d" % y, html)))


def texto(html):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", t).strip()


r = get(RAIZ + "2025")
html = r.text
print("=== CONTEXTO 'resultados' ===")
for m in list(re.finditer(r"resultados", html))[:2]:
    print(html[max(0, m.start() - 600): m.start() + 600].replace("\n", " "))
    print("-----")

print("=== MARCAS DE PAGINACION ===")
for m in list(re.finditer(r"paginat|pager|pagination|cmPag|siguiente|next", html, re.I))[:8]:
    print(html[max(0, m.start() - 150): m.start() + 300].replace("\n", " "))
    print("-----")

print("=== PRUEBAS DE PARAMETRO (2025, pagina 1 = ", nums(html, 2025), ") ===")
cands = ["?page=2", "?pagina=2", "?p=2", "?start=10", "?offset=10", "?pageNumber=2", "?currentPage=2", "?pag=2", "?paginaActual=2"]
for c in cands:
    rr = get(RAIZ + "2025" + c)
    if rr is None:
        continue
    print(c, "| status", rr.status_code, "| numeros:", nums(rr.text, 2025))

print("=== DETALLE DE UNA RESOLUCION ===")
d = get(RAIZ + "2025/resolucion-258-2025")
if d is not None:
    print("status", d.status_code)
    print(texto(d.text)[:1500])

print("=== 2021 ===")
r21 = get(RAIZ + "2021")
print("numeros 2021 visibles:", nums(r21.text, 2021))
for m in list(re.finditer(r"resultados", r21.text))[:1]:
    print(r21.text[max(0, m.start() - 300): m.start() + 300].replace("\n", " "))
