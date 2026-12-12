import json, requests

URL = "https://datos.juntadeandalucia.es/api/v0/tender-court-decisions/all?format=json"
datos = requests.get(URL, timeout=300).json()

def tiene(it):
    try:
        it["attached_file"][0]["field_adjunto_fichero"][0]["field_media_file"][0]["uri"]
        return True
    except Exception:
        return False

sin = [it for it in datos if not tiene(it)]
print("total:", len(datos), "| sin pdf por la ruta actual:", len(sin))
for it in sin[:3]:
    print(json.dumps({k: it.get(k) for k in ("resolution", "resource_number", "attached_file")},
                     ensure_ascii=False)[:1500])
    print("claves:", list(it.keys()))
