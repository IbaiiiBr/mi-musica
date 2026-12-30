// Reconocimiento de voz del propio navegador (Safari y Chrome). Solo escucha cuando se le pide.
// El navegador puede enviar el audio a Apple o Google para transcribirlo; el juego no lo guarda.
const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
export const hayEscucha = !!Rec;

const ERRORES = {
  'not-allowed': 'No hay permiso para usar el micrófono',
  'service-not-allowed': 'El dictado está desactivado en este dispositivo',
  'audio-capture': 'No se encuentra ningún micrófono',
  network: 'El reconocimiento de voz necesita internet',
  'language-not-supported': 'Este navegador no reconoce español',
};

/** Escucha hasta `segundos`. Devuelve { fin: Promise<string[]>, parar() }: los textos posibles, el primero el más probable. */
export function escuchar({ segundos = 12, onTexto } = {}) {
  let parar = () => {};
  const fin = new Promise((resolve, reject) => {
    if (!Rec) { reject(new Error('Este navegador no tiene reconocimiento de voz')); return; }
    const hechas = []; // tandas ya cerradas: Chrome corta solo tras un silencio y hay que reanudar
    let actual = [], acabado = false, error = null, activo = null;
    const limite = Date.now() + segundos * 1000;
    const textos = () => [0, 1, 2].map((k) => [...hechas, actual].map((t) => t[k] || t[0] || '').join(' ').trim()).filter(Boolean);
    const terminar = () => {
      if (acabado) return;
      acabado = true;
      clearTimeout(reloj); clearTimeout(tope);
      const t = [...new Set(textos())];
      if (!t.length && error) reject(new Error(error)); else resolve(t);
    };
    const arrancar = () => {
      const r = activo = new Rec();
      r.lang = 'es-ES'; r.continuous = true; r.interimResults = true; r.maxAlternatives = 3;
      r.onresult = (e) => {
        const res = [...e.results];
        actual = [0, 1, 2].map((k) => res.map((x) => (x[k] || x[0]).transcript).join(' '));
        onTexto?.(textos()[0] || '');
      };
      r.onerror = (e) => { if (ERRORES[e.error]) error = ERRORES[e.error]; };
      r.onend = () => {
        if (acabado) return;
        hechas.push(actual); actual = [];
        if (error || cerrando || Date.now() > limite - 800) terminar();
        else try { arrancar(); } catch { terminar(); }
      };
      r.start();
    };
    let cerrando = false;
    parar = () => {
      if (cerrando) return;
      cerrando = true;
      try { activo?.stop(); } catch { /* ya parado */ }
      tope = setTimeout(() => { try { activo?.abort(); } catch { /* nada */ } terminar(); }, 2500); // Safari a veces no avisa
    };
    let tope = 0;
    const reloj = setTimeout(() => parar(), segundos * 1000);
    try { arrancar(); } catch (err) { error = err.message; terminar(); }
  });
  return { fin, parar: () => parar() };
}
