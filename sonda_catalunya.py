import re
import requests

BASE = "https://contractacio.gencat.cat"
HEADERS = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}

r = requests.get(BASE + "/ca/contacte/tccsp/resolucions-tccsp/2015/", headers=HEADERS, timeout=60)
h = r.text
print("estado:", r.status_code, "bytes:", len(h))
i = h.find("Resoluci\u00f3 n\u00fam. 1/2015")
print("posicion del primer titulo:", i)
print(h[max(0, i - 1200): i + 1500])
print("enlaces .pdf:", len(re.findall(r'\.pdf', h)))
