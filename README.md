# Mi biblioteca musical personal

Proyecto privado con dos aplicaciones:

- **App A — Selección** (`selector/`, pendiente): web provisional para escuchar ~1.000 candidatas y elegir ~200 con AÑADIR / DESCARTAR.
- **App B — Reproductor** (`player-web/` + `ios-shell/`): reproductor para iPhone con mi biblioteca, segundo plano y mezclas.

## Estructura

| Carpeta | Qué contiene |
|---|---|
| `data/` | Datos de canciones. `library.json` es la biblioteca maestra. |
| `tools/` | Scripts: buscar en YouTube, cruzar con letras sincronizadas (LRCLIB), generar entradas. |
| `player-web/` | Reproductor (HTML/JS): interfaz (`app.js`) y motor de reproducción y mezclas (`engine.js`). |
| `ios-shell/` | App nativa mínima de iPhone que contiene el reproductor y gestiona segundo plano y pantalla bloqueada. |
| `.github/workflows/` | Compilación de la app de iPhone en la nube (Mac de GitHub, gratis). |
| `docs/` | Decisiones técnicas y guías de prueba. |

## Cómo se hace

**Probar el reproductor en el PC (silenciado):** arrancar `python -m http.server 8765 --directory player-web` y abrir `http://localhost:8765/?test=1`. Con `?test=1` todo va sin sonido.

**Regenerar la biblioteca de prueba:**
```
python tools/build_entry.py data/prueba_canciones.json data/library.json
copy data\library.json player-web\library.json
```

**Añadir una canción:** añadir `{"artist", "title", "featuring", "year"}` a la lista de entrada y regenerar. Revisar después el campo `review` y que el vídeo sea del canal oficial.

Las decisiones técnicas están en [docs/DECISIONES.md](docs/DECISIONES.md).
