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
PAG = "https://opendata.euskadi.eus/catalogo/-/resoluciones-del-organo-administrativo-de-recursos-contractuales-de-euskadi/"


def get(url, **kw):
    try:
        return requests.get(url, headers=H, timeout=90, verify=False, **kw)
    except Exception as e:
        print("  error:", e)
        return None


r = get(PAG)
html = r.text
print("pagina status", r.status_code, "| chars", len(html))
enl = sorted(set(urljoin(PAG, h) for h in re.findall(r'href=["\']([^"\']+)["\']', html)
                 if re.search(r"\.json|\.xml|\.xlsx|contenidos/|api", h, re.I)))
print("=== ENLACES DE DATOS ===")
for e in enl[:25]:
    print(e)

js = [e for e in enl if re.search(r"\.json($|\?)", e, re.I)]
print("=== JSON elegido ===", js[:1])
datos = None
if js:
    rj = get(js[0])
    print("status", rj.status_code, "| bytes", len(rj.content), "| tipo", rj.headers.get("content-type"))
    txt = rj.content.decode("utf-8-sig", errors="replace")
    try:
        datos = json.loads(txt)
    except Exception:
        m = re.search(r"\((.*)\)\s*;?\s*$", txt, re.S)
        datos = json.loads(m.group(1)) if m else None


def listas(o, ruta=""):
    out = []
    if isinstance(o, list):
        if o and isinstance(o[0], dict):
            out.append((ruta, o))
        for x in o[:3]:
            out += listas(x, ruta + "[]")
    elif isinstance(o, dict):
        for k, v in o.items():
            out += listas(v, ruta + "/" + k)
    return out


if datos is not None:
    print("tipo raiz:", type(datos).__name__, "| claves:", list(datos)[:10] if isinstance(datos, dict) else len(datos))
    ls = listas(datos)
    ruta, regs = max(ls, key=lambda x: len(x[1]))
    print("=== LISTA PRINCIPAL ===", ruta, "| registros:", len(regs))
    print("claves del primer registro:", list(regs[0].keys()))
    for rg in regs[:2]:
        print(json.dumps(rg, ensure_ascii=False)[:1800])
    print("=== ULTIMO REGISTRO ===")
    print(json.dumps(regs[-1], ensure_ascii=False)[:1200])

    urls = []

    def rec(o):
        if isinstance(o, dict):
            for v in o.values():
                rec(v)
        elif isinstance(o, list):
            for v in o:
                rec(v)
        elif isinstance(o, str) and o.startswith("http"):
            urls.append(o)

    rec(regs[:30])
    dist = Counter(re.sub(r"[0-9]+", "N", u.split("?")[0].rsplit(".", 1)[-1])[:8] for u in urls)
    print("=== TIPOS DE URL en 30 registros ===", dist.most_common(8))
    docs = [u for u in urls if re.search(r"pdf|\.doc|contenidos", u, re.I)]
    for u in docs[:4]:
        rr = get(u)
        if rr is None:
            continue
        es = rr.content[:5] == b"%PDF-"
        n = 0
        if es:
            try:
                n = len("".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(rr.content)).pages))
            except Exception as e:
                print("  error pdf:", e)
        print(u, "| status", rr.status_code, "| pdf", es, "|", len(rr.content), "bytes |", n, "caracteres")
