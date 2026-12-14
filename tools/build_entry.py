"""Crea entradas de la biblioteca cruzando LRCLIB (letra sincronizada) y YouTube.

Uso: python tools/build_entry.py data/prueba_canciones.json data/library.json
El fichero de entrada es una lista de {"artist": ..., "title": ...}.

Para cada cancion:
  1. LRCLIB -> duracion oficial y letra con tiempos.
  2. Analiza la letra -> inicio de la voz, estribillo, fin de la voz.
  3. YouTube -> el video cuya duracion coincide con la oficial (+-2 s),
     prefiriendo versiones de audio (Topic / Audio oficial) sobre videoclips.
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from collections import defaultdict

sys.path.insert(0, __file__.rsplit("tools", 1)[0] + "tools")
from yt_search import search, to_seconds  # noqa: E402

LRCLIB = "https://lrclib.net/api/search?"
UA = {"User-Agent": "biblioteca-musical-personal/0.1"}


def lrclib_all(artist, title):
    """Todas las versiones de letra que tiene LRCLIB para esa cancion."""
    res = []
    for params in ({"artist_name": artist, "track_name": title}, {"q": f"{artist} {title}"}):
        url = LRCLIB + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers=UA)
        res += json.loads(urllib.request.urlopen(req, timeout=20).read())
    seen, out = set(), []
    for r in res:
        if r["id"] not in seen:
            seen.add(r["id"])
            out.append(r)
    return out


def coverage(info):
    """Que parte de la cancion cubre la letra sincronizada (0..1)."""
    lines = parse_lrc(info.get("syncedLyrics"))
    if not lines or not info.get("duration"):
        return 0
    return lines[-1][0] / info["duration"]


def parse_lrc(lrc):
    lines = []
    for raw in (lrc or "").splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\](.*)", raw)
        if m:
            t = int(m.group(1)) * 60 + float(m.group(2))
            text = m.group(3).strip()
            if text:
                lines.append((round(t, 2), text))
    return lines


def norm(text):
    text = text.lower()
    text = re.sub(r"[^\w\s]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def structure(lines, duration):
    """Deduce intro, estribillo y final a partir de la letra sincronizada."""
    if not lines:
        return {}
    vocal_start = lines[0][0]
    vocal_end = lines[-1][0]
    # Estribillo: la secuencia de 2 lineas seguidas que mas se repite.
    pairs = defaultdict(list)
    for i in range(len(lines) - 1):
        key = norm(lines[i][1]) + " | " + norm(lines[i + 1][1])
        pairs[key].append(i)
    best = max(pairs.items(), key=lambda kv: (len(kv[1]), -kv[1][0]))
    chorus_times = [lines[i][0] for i in best[1]] if len(best[1]) > 1 else []
    # Ultima linea cantada antes de un hueco largo final: punto natural de salida.
    return {
        "vocalStart": vocal_start,
        "vocalEnd": vocal_end,
        "chorusStarts": chorus_times,
        "chorusLine": lines[best[1][0]][1] if chorus_times else None,
        "outroLength": round(duration - vocal_end, 1) if duration else None,
    }


BAD_WORDS = ("lyric", "letra", "432", "slowed", "sped", "remix", "cover", "karaoke", "8d",
             "live", "en vivo", "reverb", "instrumental", "nightcore", "extended")


def extra_artists_ok(video_title, artist, featuring):
    """Rechaza versiones con artistas invitados que no son los de la ficha (p. ej. remixes)."""
    m = re.search(r"\b(?:ft|feat|featuring)\.?\s+([^()\[\]\-–|]+)", video_title, re.I)
    if not m:
        return True
    known = norm(" ".join([artist] + featuring)).replace(" ", "")
    names = re.split(r",|&|\by\b|\band\b|\bx\b", re.sub(r"[\(\)\[\]]", "", m.group(1)), flags=re.I)
    for name in names:
        n = norm(name).replace(" ", "")
        if n and n not in known:
            return False
    return True


def video_candidates(artist, title, featuring=()):
    """Videos de YouTube ordenados de mas a menos fiables (audio oficial primero)."""
    results = search(f"{artist} {title} topic", limit=10)
    time.sleep(1)
    results += search(f"{artist} {title} audio oficial", limit=10)
    a = norm(artist).replace(" ", "")
    seen, scored = set(), []
    for r in results:
        if not r["id"] or r["id"] in seen or not to_seconds(r["length"]):
            continue
        seen.add(r["id"])
        t, ch = r["title"].lower(), norm(r["channel"]).replace(" ", "")
        if a[:6] not in ch:
            continue  # solo el canal del artista o su canal "Topic" oficial
        if not extra_artists_ok(r["title"], artist, list(featuring)):
            continue
        if norm(title).split()[0] not in norm(r["title"]):
            continue
        score = 0
        if "topic" in r["channel"].lower():
            score += 3
        if "audio" in t:
            score += 2
        if "video" in t or "official" in t:
            score -= 1  # los videoclips suelen tener intros o finales distintos
        if any(bad in t and bad not in title.lower() for bad in BAD_WORDS):
            continue
        scored.append((score, r))
    scored.sort(key=lambda x: -x[0])
    return [r for _, r in scored]


def main(src, dst):
    songs = json.load(open(src, encoding="utf-8"))
    out = []
    for s in songs:
        lyrics = [x for x in lrclib_all(s["artist"], s["title"]) if x.get("syncedLyrics")]
        video, info = None, None
        for cand in video_candidates(s["artist"], s["title"], s.get("featuring", [])):
            secs = to_seconds(cand["length"])
            match = [x for x in lyrics if x.get("duration") and abs(x["duration"] - secs) <= 2]
            if match:
                video, info = cand, max(match, key=coverage)
                break
        flags = []
        if not video:
            print("REVISAR (sin video oficial con letra que coincida):", s)
            continue
        if coverage(info) < 0.7:
            flags.append("letra incompleta")
        duration = to_seconds(video["length"])
        lines = parse_lrc(info.get("syncedLyrics"))
        entry = {
            "id": norm(s["artist"] + " " + s["title"]).replace(" ", "-"),
            "title": s["title"],
            "artist": s["artist"],
            "featuring": s.get("featuring", []),
            "year": s.get("year"),
            "duration": duration,
            "source": {"type": "youtube", "videoId": video["id"] if video else None,
                       "videoTitle": video["title"] if video else None,
                       "channel": video["channel"] if video else None},
            "structure": structure(lines, duration),
            "lrclibId": info["id"],
            "review": flags,
        }
        out.append(entry)
        print(json.dumps({"title": entry["title"], "artist": entry["artist"], "dur": duration,
                          "video": entry["source"], "cov": round(coverage(info), 2), "review": flags,
                          "structure": entry["structure"]}, ensure_ascii=False))
        time.sleep(1)
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
