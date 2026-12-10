import html
import math
import os
import re
import sys
import time
from datetime import datetime

import requests

try:
    import psycopg2 as pg
except ImportError:
    import psycopg as pg

BASE = "https://www.comunidad.madrid"
H = {"User-Agent": "Mozilla/5.0 (consulta juridica personal)"}
ORGANO = "TACP Madrid"
POR_PAGINA = 5
DSN = os.environ["DATABASE_URL_RESOLUCIONES"]


def get(n):
    for intento in range(6):
        try:
            r = requests.get(BASE + "/tacp/busquedaresoluciones?page=%d" % n, headers=H, timeout=60)
            if r.status_code == 200:
                return r.text
        except requests.RequestException:
            pass
        time.sleep(3 + intento * 5)
    return None


def limpio(s):
    s = re.sub(r"<[^>]+>", " ", s or "")
    return re.sub(r"\s+", " ", html.unescape(s)).strip()


def numero_norm(raw, fichero):
    m = re.search(r"resoluci[oó]n[_\- ]*(\d{1,4})[_\-](\d{4})", fichero or "", re.I)
    if m:
        return "%03d/%s" % (int(m.group(1)), m.group(2))
    return raw.strip()


def parse(h):
    filas = []
    for li in re.findall(r'<li class="views-row.*?</li>', h, re.S):
        mn = re.search(r'field-numero-de-resolucion.*?<a href="[^"]+">([^<]+)</a>', li, re.S)
        if not mn:
            continue
        mf = re.search(r'date-display-single"[^>]*>(\d{2}/\d{2}/\d{4})<', li)
        mb = re.search(r'views-field-body"><span class="field-content">(.*?)</span>\s*</div>', li, re.S)
        md = re.search(r'field-documento.*?<a href="([^"]+)"[^>]*>([^<]+)</a>', li, re.S)
        raw = limpio(mn.group(1))
        fichero = md.group(2).strip
