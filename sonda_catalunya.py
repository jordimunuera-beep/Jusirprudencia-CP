import io
import re
import requests
from pypdf import PdfReader

BASE = "https://contractacio.gencat.cat"
HEADERS = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}

r = requests.get(BASE + "/ca/contacte/tccsp/resolucions-tccsp/2026/", headers=HEADERS, timeout=60)
h = r.text
i = h.find(".pdf")
print("=== FRAGMENTO HTML ===")
print(h[max(0, i - 1200): i + 1500])

m = re.search(r'href="([^"]+\.pdf)"', h)
url = BASE + m.group(1)
print("=== PDF ===", url)
rp = requests.get(url, headers=HEADERS, timeout=120)
print("estado:", rp.status_code, "bytes:", len(rp.content))
lector = PdfReader(io.BytesIO(rp.content))
texto = "\n".join((p.extract_text() or "") for p in lector.pages)
print("paginas:", len(lector.pages), "caracteres de texto:", len(texto))
print(texto[:400])

rm = requests.get(BASE + "/ca/contacte/tccsp/resolucions-tccsp/", headers=HEADERS, timeout=60)
anios = sorted(set(re.findall(r"/resolucions-tccsp/(20\d\d)/", rm.text)))
print("=== ANYS ===", anios)
