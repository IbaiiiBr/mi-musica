// Guarda la partida en curso en este navegador para poder continuarla si la página se recarga.
// Es temporal: se borra al terminar la partida y caduca sola. No son estadísticas.
const CLAVE = 'partida-v1';
const CADUCA_MS = 6 * 60 * 60 * 1000;

export function guardarPartida(datos) {
  try { localStorage.setItem(CLAVE, JSON.stringify({ ...datos, fecha: Date.now() })); } catch { /* sin almacenamiento */ }
}
export function leerPartida() {
  try {
    const g = JSON.parse(localStorage.getItem(CLAVE));
    return g?.juego && g.modo && Date.now() - g.fecha < CADUCA_MS ? g : null;
  } catch { return null; }
}
export function borrarPartida() {
  try { localStorage.removeItem(CLAVE); } catch { /* nada */ }
}
