// Canción completa mediante el reproductor oficial de YouTube (IFrame Player API).
// El reproductor se muestra SIEMPRE visible (lo exigen las normas de YouTube) y solo tras acertar o revelar.
// Puede mostrar anuncios: los decide YouTube, no el juego.

let apiPromise = null;
function cargarApi() {
  if (window.YT?.Player) return Promise.resolve(window.YT);
  if (!apiPromise) {
    apiPromise = new Promise((resolve, reject) => {
      const prev = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => { prev?.(); resolve(window.YT); };
      const s = document.createElement('script');
      s.src = 'https://www.youtube.com/iframe_api';
      s.onerror = () => { apiPromise = null; reject(new Error('No se pudo cargar YouTube')); };
      document.head.appendChild(s);
    });
  }
  return apiPromise;
}

export class ReproductorYouTube {
  constructor(contenedor) {
    this.contenedor = contenedor;
    this.player = null;
  }

  /** Crea el reproductor y empieza a sonar. onError(codigo) si el vídeo no se puede incrustar. */
  async reproducir(videoId, { onError, onPlaying } = {}) {
    this.destruir();
    const YT = await cargarApi();
    const host = document.createElement('div');
    this.contenedor.appendChild(host);
    await new Promise((resolve) => {
      this.player = new YT.Player(host, {
        videoId,
        width: '100%',
        height: '100%',
        host: 'https://www.youtube-nocookie.com',
        playerVars: { autoplay: 1, rel: 0, modestbranding: 1, playsinline: 1 },
        events: {
          onReady: (e) => { e.target.playVideo(); resolve(); },
          onError: (e) => { onError?.(e.data); resolve(); },
          onStateChange: (e) => { if (e.data === YT.PlayerState.PLAYING) onPlaying?.(); },
        },
      });
    });
  }

  detener() {
    try { this.player?.stopVideo?.(); } catch { /* nada */ }
  }

  destruir() {
    try { this.player?.destroy?.(); } catch { /* nada */ }
    this.player = null;
    this.contenedor.innerHTML = '';
  }
}

/**
 * Búsqueda opcional con YouTube Data API v3 (solo si el usuario ha puesto su clave gratuita en data/ajustes.json).
 * Cada búsqueda gasta 100 unidades de la cuota gratuita diaria (10.000) => ~100 búsquedas/día.
 * El resultado se recuerda en este navegador para no repetir búsquedas.
 */
export async function buscarVideo(cancion, apiKey) {
  const claveCache = `yt-v1:${cancion.id}`;
  try { const c = localStorage.getItem(claveCache); if (c) return c; } catch { /* sin almacenamiento */ }
  const q = `${cancion.artistas[0]} ${cancion.titulo}`;
  const url = `https://www.googleapis.com/youtube/v3/search?part=snippet&type=video&videoEmbeddable=true&maxResults=1&q=${encodeURIComponent(q)}&key=${encodeURIComponent(apiKey)}`;
  const res = await fetch(url);
  if (!res.ok) throw new Error(`YouTube API ${res.status}`);
  const data = await res.json();
  const id = data.items?.[0]?.id?.videoId || null;
  if (id) { try { localStorage.setItem(claveCache, id); } catch { /* nada */ } }
  return id;
}

export function enlaceBusquedaYouTube(cancion) {
  return `https://www.youtube.com/results?search_query=${encodeURIComponent(`${cancion.artistas[0]} ${cancion.titulo}`)}`;
}

export function enlaceSpotify(cancion) {
  // Abre la búsqueda en la aplicación de Spotify del ordenador (es un enlace, no usa la API de Spotify).
  return `spotify:search:${encodeURIComponent(`${cancion.titulo} ${cancion.artistas[0]}`)}`;
}
export function enlaceSpotifyWeb(cancion) {
  return `https://open.spotify.com/search/${encodeURIComponent(`${cancion.titulo} ${cancion.artistas[0]}`)}`;
}
