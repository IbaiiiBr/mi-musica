"""Archivo del MODO NORMAL: todas las canciones enteras, en el orden de la lista, sin mezclas.

Cada cancion se iguala de volumen (todas suenan parecido de fuerte) y se escriben seguidas en un
solo archivo (asi suena sin cortes con la pantalla bloqueada). La lista de canciones va dentro del
archivo, igual que en la sesion de mezclas, con "modo": "normal".

Uso: python -X utf8 -I tools/dj/normal.py
Salida: mezclas/normal.m4a + .json (no se sube a ningun sitio)
"""
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mezclar import SR, decodificar, incrustar_lista, rampa  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
OBJ = -16.0  # volumen objetivo (RMS de las partes con sonido), un poco mas suave que la fiesta
PAUSA = 0.8  # segundos entre canciones (como un reproductor normal)


def volumen(x):
    """RMS (dB) de las ventanas con sonido (ignora silencios y partes muy flojas)."""
    m = x.mean(1)
    w = int(0.4 * SR)
    n = len(m) // w
    db = 10 * np.log10((m[:n * w].reshape(n, w) ** 2).mean(1) + 1e-12)
    activos = db[db > np.percentile(db, 20)]
    return float(10 * np.log10(np.mean(10 ** (activos / 10))))


def main():
    canc = [g for g in json.loads((RAIZ / "data/mi_playlist_generos.json").read_text(encoding="utf-8"))
            if g.get("parte", 1) == 1]  # la segunda "parte" es la misma cancion: aqui solo una vez
    salida = RAIZ / "mezclas" / "normal.m4a"
    temporal = RAIZ / "mezclas" / "normal.tmp.m4a"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-",
                            "-af", "alimiter=limit=0.89:attack=5:release=60:level=false",
                            "-c:a", "aac", "-b:a", "128k", str(temporal)], stdin=subprocess.PIPE)
    escrito, lista = 0, []
    hueco = np.zeros((int(PAUSA * SR), 2), np.float32)
    for k, c in enumerate(canc):
        x = decodificar(next((RAIZ / "musica").glob(f"{c['videoId']}.*")))
        g = float(np.clip(OBJ - volumen(x), -12, 9))
        x = x * 10 ** (g / 20)
        m = int(0.005 * SR)
        x[:m] *= rampa(m, 0, 1)[:, None]
        x[-m:] *= rampa(m, 1, 0)[:, None]
        inicio = escrito / SR
        enc.stdin.write(np.clip(x, -4, 4).astype(np.float32).tobytes())
        escrito += len(x)
        lista.append({"n": k + 1, "videoId": c["videoId"], "t": c["t"], "a": c["a"], "genero": c["genero"],
                      "anio": c["anio"], "inicio": round(inicio, 3), "dominante": round(inicio, 3),
                      "duracion": round(len(x) / SR, 3), "entrada": "normal"})
        if k + 1 < len(canc):
            enc.stdin.write(hueco.tobytes())
            escrito += len(hueco)
        print(f"{k + 1}/{len(canc)} {c['t'][:40]:40} {g:+.1f} dB", flush=True)
    enc.stdin.close()
    enc.wait()
    sesion = {"nombre": "normal", "modo": "normal", "version": time.strftime("%Y-%m-%d %H:%M"),
              "duracion": round(escrito / SR, 3), "canciones": lista}
    (RAIZ / "mezclas" / "normal.json").write_text(json.dumps(sesion, ensure_ascii=False, indent=1), encoding="utf-8")
    incrustar_lista(temporal, salida, sesion)
    temporal.unlink()
    print(f"listo: {salida.name} {escrito / SR / 3600:.2f} h, {len(lista)} canciones")


if __name__ == "__main__":
    main()
