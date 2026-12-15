"""Servidor local de la app de elección (solo en este PC).

    python tools/servidor_selector.py        -> abre http://localhost:8766

- Sirve la carpeta selector/ y data/candidatas.json.
- GET  /api/estado      -> progreso guardado (data/seleccion.json)
- POST /api/estado      -> guarda el progreso (lo manda la página en cada decisión)
- GET  /api/playlist    -> descarga "Mis canciones.playlist" para importar en Demus
Solo escucha en 127.0.0.1: nadie de fuera puede entrar.
"""
import json
import os
import sys
import threading
import webbrowser
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, "tools"))
import demus_playlist  # noqa: E402

PUERTO = 8766
ESTADO = os.path.join(RAIZ, "data", "seleccion.json")
CANDIDATAS = os.path.join(RAIZ, "data", "candidatas.json")
cerrojo = threading.Lock()


def leer_estado():
    if os.path.exists(ESTADO):
        with open(ESTADO, encoding="utf-8") as f:
            return json.load(f)
    return {"decisiones": {}, "orden": None}


class Manejador(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=os.path.join(RAIZ, "selector"), **k)

    def log_message(self, *a):
        pass

    def responder(self, codigo, cuerpo, tipo="application/json; charset=utf-8", extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path == "/candidatas.json":
            with open(CANDIDATAS, "rb") as f:
                return self.responder(200, f.read())
        if self.path == "/api/estado":
            with cerrojo:
                return self.responder(200, json.dumps(leer_estado(), ensure_ascii=False).encode())
        if self.path == "/api/playlist":
            with cerrojo:
                estado = leer_estado()
            with open(CANDIDATAS, encoding="utf-8") as f:
                cand = {c["id"]: c for c in json.load(f)}
            # en el orden en que se añadieron
            ids = sorted((i for i, d in estado["decisiones"].items() if d["v"] == "si" and i in cand),
                         key=lambda i: estado["decisiones"][i]["t"])
            canciones = [{
                "id": c["id"], "title": c["title"], "artistName": ", ".join(c["artists"]),
                "artistId": (c.get("artistIds") or [None])[0], "albumTitle": c.get("album"),
                "albumId": c.get("albumId"), "duration": c["duration"],
                "artwork": c.get("portadaPeque"),
                "releaseDate": f"{c['year']}-01-01T00:00:00.000Z" if c.get("year") else None,
            } for c in (cand[i] for i in ids)]
            datos = demus_playlist.crear(canciones, "Mis canciones")
            return self.responder(200, datos, "application/octet-stream", {
                "Content-Disposition": 'attachment; filename="Mis canciones.playlist"'})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/estado":
            return self.responder(404, b"{}")
        n = int(self.headers.get("Content-Length", 0))
        if n > 5_000_000:
            return self.responder(413, b"{}")
        try:
            nuevo = json.loads(self.rfile.read(n))
            assert isinstance(nuevo.get("decisiones"), dict)
        except Exception:
            return self.responder(400, b"{}")
        nuevo["guardado"] = datetime.now().isoformat(timespec="seconds")
        with cerrojo:
            tmp = ESTADO + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(nuevo, f, ensure_ascii=False, indent=0)
            os.replace(tmp, ESTADO)
        return self.responder(200, b'{"ok":true}')


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    url = f"http://localhost:{PUERTO}/"
    print("App de eleccion en", url, "(cierra esta ventana para pararla)")
    if "--sin-navegador" not in sys.argv:
        webbrowser.open(url)
    srv.serve_forever()
