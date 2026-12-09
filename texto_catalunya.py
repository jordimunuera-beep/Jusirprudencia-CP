import io
import os
import re
import time

import psycopg
import requests
from pypdf import PdfReader

HEADERS = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
LIMITE = int(os.environ.get("LIMITE", "50"))


def extraer(contenido):
    lector = PdfReader(io.BytesIO(contenido))
    t = "\n".join((p.extract_text() or "") for p in lector.pages)
    t = t.replace("\x00", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n\n", t)
    return t.strip()


def candidatos(enlace, anio):
    yield enlace
    if "exteriors.gencat.cat" in enlace:
        nombre = enlace.rsplit("/", 1)[-1]
        yield "https://contractacio.gencat.cat/web/.content/contacte/tccsp/resolucions/%s/%s" % (anio, nombre)


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        with con.cursor() as cur:
            cur.execute(
                "SELECT id, enlace, anio FROM resoluciones "
                "WHERE organo = %s AND texto IS NULL AND enlace IS NOT NULL "
                "ORDER BY fecha DESC NULLS LAST LIMIT %s",
                ("TCCSP Cataluña", LIMITE))
            pendientes = cur.fetchall()
        ok = fallos = vacios = 0
        for id_, enlace, anio in pendientes:
            texto = None
            usado = enlace
            for url in candidatos(enlace, anio):
                try:
                    r = requests.get(url, headers=HEADERS, timeout=120)
                    if r.ok and r.content[:5] == b"%PDF-":
                        texto = extraer(r.content)
                        usado = url
                        break
                except Exception as e:
                    print("ERROR", id_, url, e)
            if texto is None:
                fallos += 1
                print("FALLO", id_, enlace)
                time.sleep(0.5)
                continue
            if len(texto) < 200:
                texto = "[SIN TEXTO EXTRAIBLE]"
                vacios += 1
            with con.cursor() as cur:
                cur.execute("UPDATE resoluciones SET texto = %s, enlace = %s WHERE id = %s",
                            (texto, usado, id_))
            con.commit()
            ok += 1
            time.sleep(0.5)
        print("Procesadas:", ok, "| fallos de descarga:", fallos, "| sin texto:", vacios)


main()
