import re, requests

BASE = "https://www.juntadeandalucia.es/organismos/tarc/servicios/resoluciones.html"
H = {"User-Agent": "Mozilla/5.0"}

for params in ({"page": 0}, {"page": 1}, {"busqueda": "794/2025", "buscar": "Buscar", "filtrar_por_fechas": "por_anno"}):
    r = requests.get(BASE, params=params, headers=H, timeout=60)
    t = r.text
    print("==", params, r.status_code, len(t))
    pdfs = re.findall(r'href="([^"]*\.pdf)"', t)
    print("pdfs:", len(pdfs), pdfs[:3])
    for m in list(re.finditer(r"Resoluci[oó]n[ _]*(\d+)[ /_]+(\d{4})", t))[:3]:
        print("  ", t[max(0, m.start()-200): m.end()+300].replace("\n", " ")[:500])
    pag = re.findall(r"page=(\d+)", t)
    print("max page:", max(map(int, pag)) if pag else None)
