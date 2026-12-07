import re
import requests
from html.parser import HTMLParser

BASE = "https://contractacio.gencat.cat"
LISTADO = BASE + "/ca/contacte/tccsp/resolucions-tccsp/2026/"
HEADERS = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}


class Enlaces(HTMLParser):
    def __init__(self):
        super().__init__()
        self.enlaces = []
        self._href = None
        self._texto = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href = dict(attrs).get("href")
            self._texto = []

    def handle_data(self, data):
        if self._href is not None:
            self._texto.append(data.strip())

    def handle_endtag(self, tag):
        if tag == "a" and self._href is not None:
            texto = " ".join(t for t in self._texto if t)
            self.enlaces.append((self._href, texto))
            self._href = None


def leer(url):
    r = requests.get(url, headers=HEADERS, timeout=60)
    print("URL:", url, "| estado:", r.status_code, "| bytes:", len(r.text))
    p = Enlaces()
    p.feed(r.text)
    return r, p.enlaces


r, lista = leer(LISTADO)
res = [e for e in lista if "/resolucio/" in e[0].lower() or e[1].startswith("Resoluci")]
print("Enlaces de resolucion:", len(res))
for h, t in res[:5]:
    print("  ", h, "|", t)
pag = [e for e in lista if "page" in e[0].lower() or "gina" in e[1].lower()]
print("Enlaces de paginacion:", len(pag))
for h, t in pag[:12]:
    print("  ", h, "|", t)

if res:
    h = res[0][0]
    url = h if h.startswith("http") else BASE + h
    r2, _ = leer(url)
    txt = re.sub(r"<[^>]+>", " ", r2.text)
    print("Longitud del texto:", len(txt))
    print("Contiene 'Sentit de la resolució':", "Sentit de la resoluci" in txt)
