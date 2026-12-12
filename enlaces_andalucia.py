import os, re, html, time, requests, psycopg

BASE = "https://www.juntadeandalucia.es"
LISTA = BASE + "/organismos/tarc/servicios/resoluciones.html"
H = {"User-Agent": "Mozilla/5.0"}
PAT = re.compile(r'<a href="\s*(/sites/default/files/[^"]+?\.pdf)\s*">\s*(Resoluci[^<]*?)\s*</a>', re.I)
NUM = re.compile(r"^Resoluci[oó]n\s+(\d+)\s*/\s*(\d{4})$", re.I)

url_db = os.environ.get("DATABASE_URL_RESOLUCIONES") or os.environ["DATABASE_URL"]
con = psycopg.connect(url_db)
k = con.cursor()

def pagina(n):
    for _ in range(4):
        try:
            r = requests.get(LISTA, params={"page": n}, headers=H, timeout=60)
            if r.status_code == 200:
                return r.text
        except requests.RequestException:
            pass
        time.sleep(3)
    return None

t0 = time.time()
vistos = {}
n = 0
ultima = 702
while n <= ultima:
    t = pagina(n)
    if t is None:
        print("fallo pagina", n, flush=True); n += 1; continue
    if n == 0:
        pags = [int(x) for x in re.findall(r"page=(\d+)", t)]
        if pags: ultima = max(pags)
    for href, titulo in PAT.findall(t):
        m = NUM.match(html.unescape(titulo).strip())
        if m:
            vistos.setdefault(f"{int(m.group(1))}/{m.group(2)}", BASE + href.strip())
    if n % 50 == 0:
        print(f"{n}/{ultima} | {len(vistos)} enlaces | {int((time.time()-t0)/60)} min", flush=True)
    n += 1
    time.sleep(0.3)

print("enlaces leidos:", len(vistos), flush=True)
act = 0
k.execute("create temp table tmp_enl (num text, enlace text)")
with k.copy("copy tmp_enl (num, enlace) from stdin") as cp:
    for num, enlace in vistos.items():
        cp.write_row((num, enlace))
print("subidos a tabla temporal", flush=True)

k.execute("""update resoluciones r set enlace = t.enlace
             from tmp_enl t
             where r.organo = 'TARC Andalucía'
               and regexp_replace(trim(r.numero), '^Resoluci[oó]n\\s+', '') = t.num
               and (r.enlace is null or r.enlace = '')""")
print("filas actualizadas:", k.rowcount, flush=True)
con.commit()

k.execute("""select count(*) from resoluciones
             where organo = 'TARC Andalucía' and (enlace is null or enlace = '')""")
print("quedan sin enlace:", k.fetchone()[0])
