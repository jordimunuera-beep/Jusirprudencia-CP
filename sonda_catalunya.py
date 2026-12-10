import re

import requests

BASE = "https://www.comunidad.madrid"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}


def pagina(n, extra=""):
    r = requests.get(BASE + "/tacp/busquedaresoluciones?page=%d%s" % (n, extra), headers=H, timeout=60)
    return r.text


def numeros(h):
    return re.findall(r"Resoluci(?:ó|&oacute;|o)n:\s*(?:</[^>]+>\s*)*(?:<[^>]+>\s*)*([0-9/]+)", h)


h0 = pagina(0)
i = h0.find("registros de")
print("posicion:", i)
print(h0[i: i + 3500])
print("numeros pag 0:", numeros(h0))
print("numeros pag 1:", numeros(pagina(1)))
print("numeros pag 100:", numeros(pagina(100)))
print("hrefs con 'resolucion':", re.findall(r'href="([^"]*resoluci[^"]*)"', h0, re.I)[:8])
for extra in ("&items_per_page=50", "&items_per_page=100"):
    print(extra, "->", len(numeros(pagina(0, extra))), "resoluciones")
