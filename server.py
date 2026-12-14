# server.py
import os
import psycopg
from psycopg.rows import dict_row
from fastmcp import FastMCP

mcp = FastMCP("jurisprudencia-cp")
DSN = os.environ["DATABASE_URL_RESOLUCIONES"]

def q(sql, params=()):
    with psycopg.connect(DSN, row_factory=dict_row) as c:
        return c.execute(sql, params).fetchall()

@mcp.tool
def buscar_doctrina(consulta: str, organo: str | None = None, limite: int = 8) -> list[dict]:
    """Busca resoluciones de tribunales administrativos de contratacion por texto.
    Vinculan a las partes pero NO son jurisprudencia."""
    sql = """
      SELECT id, organo, numero, fecha, enlace,
             ts_headline('spanish', texto, websearch_to_tsquery('spanish', %s),
                         'MaxFragments=2,MaxWords=40') AS extracto
      FROM resoluciones
      WHERE to_tsvector('spanish', texto) @@ websearch_to_tsquery('spanish', %s)
        AND (%s::text IS NULL OR organo = %s)
      ORDER BY fecha DESC LIMIT %s"""
    return q(sql, (consulta, consulta, organo, organo, min(limite, 15)))

@mcp.tool
def obtener_resolucion(id: int) -> dict:
    """Devuelve una resolucion con su texto y enlace original."""
    r = q("SELECT id, organo, numero, fecha, enlace, texto FROM resoluciones WHERE id=%s", (id,))
    return r[0] if r else {"error": "no encontrada"}

@mcp.tool
def buscar_jurisprudencia_ts(tema: str, solo_verificadas: bool = False, limite: int = 8) -> list[dict]:
    """Sentencias del Tribunal Supremo (si crean jurisprudencia) por tema o doctrina."""
    sql = """
      SELECT ecli, roj, fecha, seccion, recurso, tema, doctrina, enlace,
             veces_citada, verificada
      FROM jurisprudencia_ts
      WHERE (tema ILIKE %s OR doctrina ILIKE %s)
        AND tema NOT ILIKE 'NO CONTRATACION%%'
        AND (NOT %s OR verificada)
      ORDER BY veces_citada DESC LIMIT %s"""
    p = f"%{tema}%"
    return q(sql, (p, p, solo_verificadas, min(limite, 15)))

if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=8000)
