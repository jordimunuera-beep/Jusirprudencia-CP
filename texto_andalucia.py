import os, io, time, requests, psycopg
from pypdf import PdfReader

def limpio(t):
    return t.encode("utf-8", "ignore").decode("utf-8").replace("\x00", "")

con = psycopg.connect(os.environ["DATABASE_URL_RESOLUCIONES"])
k = con.cursor()
k.execute("""select id, enlace from resoluciones
             where organo = 'TARC Andalucía' and enlace like '%.pdf'
             and (texto is null or texto = '') order by id""")
filas = k.fetchall()
print("pendientes:", len(filas), flush=True)

t0 = time.time(); lote = []; ok = fallos = vacios = 0
def guardar():
    global lote
    if lote:
        k.executemany("update resoluciones set texto = %s where id = %s", lote)
        con.commit(); lote = []

for n, (i, url) in enumerate(filas, 1):
    try:
        r = requests.get(url, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        txt = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(r.content)).pages)
        txt = limpio(txt).strip()
        if txt:
            lote.append((txt, i)); ok += 1
        else:
            vacios += 1
    except Exception as e:
        fallos += 1; print("fallo:", url, str(e)[:80], flush=True)
    if len(lote) >= 25: guardar()
    if n % 100 == 0:
        print(f"{n}/{len(filas)} | {int((time.time()-t0)/60)} min", flush=True)
guardar()
print(f"Procesadas: {ok} | fallos: {fallos} | sin texto: {vacios}")
