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


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        with con.cursor() as cur:
            cur.execute(
                "SELECT id, enlace FROM resoluciones "
                "WHERE organo = %s AND texto IS NULL AND enlace IS NOT NULL "
                "ORDER BY fecha DESC NULLS LAST LIMIT %s",
                ("TCCSP Cataluña", LIMITE))
            pendientes = cur.fetchall()
        ok = fallos = vacios = 0
        for id_, enlace in pendientes:
            try:
                r = requests.get(enlace, headers=HEADERS, timeout=120)
                r.raise_for_status()
                texto = extraer(r.content)
            except Exception as e:
                fallos += 1
                print("FALLO", id_, enlace, e)
                time.sleep(0.5)
                continue
            if len(texto) < 200:
                texto = "[SIN TEXTO EXTRAIBLE]"
                vacios += 1
            with con.cursor() as cur:
                cur.execute("UPDATE resoluciones SET texto = %s WHERE id = %s", (texto, id_))
            con.commit()
            ok += 1
            time.sleep(0.5)
        print("Procesadas:", ok, "| fallos de descarga:", fallos, "| sin texto:", vacios)


main()
