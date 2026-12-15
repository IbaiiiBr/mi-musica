# Formato de las listas de Demus (`.playlist`)

Descubierto el 15/12/2026 a partir de una lista de prueba exportada desde Demus en el iPhone
(Playlists → mantener pulsada → Compartir → Guardar en Archivos).

- El archivo es **JSON en UTF-8 comprimido con XZ**, sin suma de control (`check = NONE`).
  Recomprimir el JSON original con `lzma.CHECK_NONE` da exactamente la misma cabecera.
- Para importarlo en el iPhone: abrir el archivo en la app Archivos → Compartir → icono de Demus
  (o en Demus: Playlists → "Agregar lista de reproducción desde archivo").

## Estructura

```json
{
  "createdDate": "2026-12-15T21:02:17.872Z",
  "title": "Prueba",
  "itemCount": 3,
  "songs": [
    {
      "id": "e3GKZDhLy8A",                 // videoId de YouTube Music (lo que suena)
      "title": "Y Si La Ves",
      "artistName": "Ñejo",
      "artistId": "UC73Rz2XUqTynb5plO5g1e_w", // canal del artista en YouTube Music
      "albumTitle": "Y Si La Ves",
      "albumId": "MPREb_k17w7OWVofp",         // browseId del álbum en YouTube Music
      "albumIndex": 0,
      "duration": 199,                        // segundos
      "releaseDate": "2013-12-15T21:02:37.802Z",
      "artwork": "https://yt3.googleusercontent.com/...=w60-h60-l90-rj",
      "artistImage": "https://yt3.googleusercontent.com/...",
      "genre": null,
      "lyrics": null
    }
  ],
  "thumbnailUrl": null,
  "thumbnailData": null
}
```

Todos los identificadores son de **YouTube Music**, así que las candidatas se sacan de ahí
(`ytmusicapi`, sin cuenta) y cada canción ya lleva lo que Demus necesita.

Herramienta: `tools/demus_playlist.py` (crear y leer archivos `.playlist`).

**Sin probar todavía:** que Demus acepte un archivo creado por nosotros, y si funciona con
campos opcionales vacíos (artistId, albumId, artwork...). Probar con 2-3 canciones antes de la lista final.
