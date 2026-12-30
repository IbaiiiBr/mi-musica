// Comportamiento de «app» en el móvil: pantalla completa, sin zoom accidental y sin que se apague la pantalla.
const tactil = matchMedia('(pointer: coarse)').matches;
const instalada = navigator.standalone === true || matchMedia('(display-mode: standalone), (display-mode: fullscreen)').matches;
const esIPhone = /iPhone|iPod/.test(navigator.userAgent);

export function prepararMovil() {
  if (!tactil) return;
  // Safari ignora «user-scalable=no»: hay que cancelar el gesto de pellizcar.
  for (const t of ['gesturestart', 'gesturechange']) document.addEventListener(t, (e) => e.preventDefault(), { passive: false });
  // Espacio visible con el teclado abierto, para que la lista del buscador no quede tapada.
  const vv = window.visualViewport;
  if (vv) {
    const medir = () => document.documentElement.style.setProperty('--alto-visible', `${Math.round(vv.height)}px`);
    vv.addEventListener('resize', medir);
    medir();
  }
  const campo = document.getElementById('campoBusqueda');
  campo.addEventListener('focus', () => setTimeout(() => {
    if (document.activeElement === campo) campo.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, 350));
  // En iPhone una web no puede ponerse sola a pantalla completa: solo si se añade a la pantalla de inicio.
  if (esIPhone && !instalada) document.getElementById('ayudaInstalar').hidden = false;
}

/** Android y tabletas: pantalla completa al pulsar Jugar. */
export function pantallaCompleta() {
  if (!tactil || instalada || document.fullscreenElement) return;
  document.documentElement.requestFullscreen?.({ navigationUI: 'hide' })?.catch(() => { /* no permitido */ });
}

let bloqueo = null;
let quiereEncendida = false;
export async function mantenerEncendida(si) {
  quiereEncendida = si;
  if (!si) { bloqueo?.release().catch(() => {}); bloqueo = null; return; }
  if (bloqueo && !bloqueo.released) return;
  try {
    const b = await navigator.wakeLock?.request('screen');
    if (quiereEncendida) bloqueo = b; else b?.release();
  } catch { /* no disponible */ }
}
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && quiereEncendida) mantenerEncendida(true);
});
