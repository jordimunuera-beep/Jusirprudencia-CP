#!/usr/bin/env python3
"""Carga metadatos y texto de sentencias del TS (PDF del CENDOJ) en jurisprudencia_ts.

Uso:
  python cargar_ts.py CARPETA_PDF            # simulacion: solo muestra lo que haria
  python cargar_ts.py CARPETA_PDF --aplicar  # escribe en Neon
  python cargar_ts.py CARPETA_PDF --aplicar --sin-texto

Usa DATABASE_URL_RESOLUCIONES con un rol que pueda ESCRIBIR (no mcp_lectura).
No toca tema, doctrina, enlace, veces_citada ni verificada.
"""
import os, re, sys, glob, unicodedata, datetime
import pypdf

def limpiar(t):
    t = unicodedata.normalize("NFKC", t).replace("\x00", "")
    return re.sub(r"[ \t]+\n", "\n", t).strip()

def parsear(ruta):
    r = pypdf.PdfReader(ruta)
    texto = limpiar("\n".join((p.extract_text() or "") for p in r.pages))
    h = texto[:1500]
    def g(p):
        m = re.search(p, h, re.S)
        return m.group(1).strip() if m else None
    ecli = g(r"(ECLI:ES:TS:\d+:\d+)")
    f = g(r"Fecha:\s*(\d\d/\d\d/\d{4})")
    return dict(
        ecli=ecli,
        roj=g(r"Roj:\s*(STS\s*\d+/\d+)"),
        seccion=g(r"Secci[oó]n:\s*(\d+)"),
        fecha=datetime.datetime.strptime(f, "%d/%m/%Y").date() if f else None,
        recurso=g(r"N[ºo] de Recurso:\s*([^\n]+)"),
        texto=texto,
    )

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    aplicar = "--aplicar" in sys.argv
    con_texto = "--sin-texto" not in sys.argv
    carpeta = args[0] if args else "."
    pdfs = sorted(glob.glob(os.path.join(carpeta, "*ECL*-ES-TS-*.pdf")))
    datos = [parsear(p) for p in pdfs]
    print(f"{len(datos)} PDF leidos")
    for d in datos:
        print(d["ecli"], d["roj"], d["fecha"], "sec", d["seccion"], d["recurso"], len(d["texto"]))
    if not aplicar:
        print("Simulacion: usa --aplicar para escribir.")
        return
    try:
        import psycopg as pg
    except ImportError:
        import psycopg2 as pg
    con = pg.connect(os.environ["DATABASE_URL_RESOLUCIONES"])
    cur = con.cursor()
    if con_texto:
        cur.execute("ALTER TABLE jurisprudencia_ts ADD COLUMN IF NOT EXISTS texto text")
    ok = faltan = 0
    for d in datos:
        sets = "roj=%s, fecha=%s, seccion=%s, recurso=%s"
        vals = [d["roj"], d["fecha"], d["seccion"], d["recurso"]]
        if con_texto:
            sets += ", texto=%s"
            vals.append(d["texto"])
        cur.execute(f"UPDATE jurisprudencia_ts SET {sets} WHERE ecli=%s", vals + [d["ecli"]])
        if cur.rowcount:
            ok += 1
        else:
            faltan += 1
            print("NO EXISTE en la tabla:", d["ecli"])
    con.commit()
    print(f"Actualizadas: {ok}. No encontradas: {faltan}.")

if __name__ == "__main__":
    main()
