// Fuente de audio: previews oficiales de 30 s de la API pública de Deezer.
// Los enlaces de preview caducan en minutos, por eso se piden al preparar cada ronda (nunca se guardan).
import { CONFIG } from '../config.js';

/** Error de conexión (servidor local, internet o Deezer caídos): la canción NO se descarta. */
export class ErrorRed extends Error {
  constructor(msg) { super(msg); this.red = true; }
}

/** fetch con tiempo máximo: nunca se queda esperando para siempre. */
export async function fetchConLimite(url, ms, opciones = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), ms);
  try {
    return await fetch(url, { ...opciones, signal: ctrl.signal });
  } catch (err) {
    throw new ErrorRed(err.name === 'AbortError' ? 'La conexión tarda demasiado' : 'Sin conexión');
  } finally {
    clearTimeout(timer);
  }
}

let contadorJsonp = 0;
/** Consulta a Deezer sin servidor propio: su API no admite CORS, pero sí JSONP. */
function pedirJsonp(url, ms) {
  return new Promise((resolve, reject) => {
    const nombre = `__deezer${++contadorJsonp}`;
    const s = document.createElement('script');
    const limpiar = () => { clearTimeout(timer); s.remove(); };
    const fallar = (msg) => {
      limpiar();
      window[nombre] = () => { delete window[nombre]; }; // por si la respuesta llega tarde
      reject(new ErrorRed(msg));
    };
    const timer = setTimeout(() => fallar('La conexión tarda demasiado'), ms);
    window[nombre] = (datos) => { limpiar(); delete window[nombre]; resolve(datos); };
    s.onerror = () => fallar('Sin conexión');
    s.src = `${url}&callback=${nombre}`;
    document.head.appendChild(s);
  });
}

async function pedirIntermediario(deezerId) {
  const res = await fetchConLimite(CONFIG.trackApi(deezerId), CONFIG.trackTimeoutMs, { cache: 'no-store' });
  if (res.status >= 500) throw new ErrorRed('Deezer no responde');
  if (!res.ok) throw new Error('Deezer no responde');
  return res.json();
}

export async function obtenerPista(deezerId) {
  const t = CONFIG.usarIntermediario
    ? await pedirIntermediario(deezerId)
    : await pedirJsonp(CONFIG.trackJsonp(deezerId), CONFIG.trackTimeoutMs);
  if (t.error) {
    // Deezer limita las peticiones por segundo: eso no significa que la canción no exista.
    if (t.error.code === 4 || /quota/i.test(t.error.message || '')) throw new ErrorRed('Deezer pide esperar un momento');
    throw new Error(t.error.message || 'Canción no encontrada en Deezer');
  }
  if (!t.readable || !t.preview) throw new Error('Esta canción no tiene preview disponible');
  return {
    preview: t.preview,
    portada: t.album?.cover_xl || t.album?.cover_big || null,
    album: t.album?.title || null,
    enlaceDeezer: t.link || null,
    duracionTotal: t.duration || null,
  };
}
