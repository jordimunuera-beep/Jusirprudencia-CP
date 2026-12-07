import re
import html
import os
import psycopg
import requests

URL = "https://datos.juntadeandalucia.es/api/v0/tender-court-decisions/all?format=json"
BASE_PDF = "https://www.juntadeandalucia.es"


def primero(lista, clave):
    if isinstance(lista, list) and lista:
        return lista[0].get(clave)
    return None


def pdf(item):
    try:
        f = item["attached_file"][0]["field_adjunto_fichero"][0]["field_media_file"][0]
        return BASE_PDF + f["uri"]
    except (KeyError, IndexError, TypeError):
        return None
        
def limpiar(t):
    if not t:
        return t
    return html.unescape(re.sub(r"<[^>]+>", "", t)).strip()

def main():
    r = requests.get(URL, timeout=300)
    r.raise_for_status()
    datos = r.json()
    filas = []
    for it in datos:
        filas.append((
            "TARC Andalucía",
            primero(it.get("resolution"), "resolution_number"),
            primero(it.get("resolution"), "resolution_date"),
            "Resolución administrativa",
            "Resolución administrativa",
            primero(it.get("type_contract"), "type_contract"),
            limpiar(it.get("description")),
            primero(it.get("resolution_type"), "resolution_type"),
            it.get("resource_number"),
            primero(it.get("contested_act"), "contested_act"),
            pdf(it),
        ))
    sql = """
    INSERT INTO resoluciones
      (organo, numero, fecha, tipo, valor, tipo_contrato, materia,
       fallo, num_recurso, acto_recurrido, enlace)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT (organo, numero, fecha) DO UPDATE SET
      materia = EXCLUDED.materia, fallo = EXCLUDED.fallo,
      tipo_contrato = EXCLUDED.tipo_contrato,
      num_recurso = EXCLUDED.num_recurso,
      acto_recurrido = EXCLUDED.acto_recurrido,
      enlace = EXCLUDED.enlace
    """
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        with con.cursor() as cur:
            cur.executemany(sql, filas)
        con.commit()
    fechas = [f[2] for f in filas if f[2]]
    print("Registros leidos:", len(filas))
    print("Fecha minima:", min(fechas), "Fecha maxima:", max(fechas))


main()
