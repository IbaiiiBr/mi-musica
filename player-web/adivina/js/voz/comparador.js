// Compara lo que se ha entendido al cantar con la letra de una canción.
// El reconocimiento de voz se equivoca mucho con el canto, así que:
//  - las palabras se comparan por cómo suenan en español (b/v, ll/y, c/s/z, h muda, eses finales…) y admiten errores;
//  - se busca el tramo de la letra que mejor encaja, esté donde esté, permitiendo palabras de más o de menos;
//  - las palabras muy comunes («que», «la», «yo»…) puntúan poco, y decir solo el título no vale.
const COMUNES = new Set(('a al ay ah eh oh uh yeh yeah ey de del el la los las lo un una unos unas y o e que q se si no me te le les nos mi mis tu tus su sus '
  + 'yo tu el ella en con por para pa pal sin es soy eres son esta estoy estas este esto eso ese como cuando donde porque pero mas ya muy hoy asi va voy vas the you i to and baby bebe').split(' '));

export function fonetica(palabra) {
  return palabra
    .replace(/ñ/g, 'ni').replace(/qu(?=[ei])/g, 'k').replace(/gu(?=[ei])/g, 'G').replace(/g(?=[ei])/g, 'j').replace(/G/g, 'g')
    .replace(/c(?=[ei])/g, 's').replace(/ch/g, 'X').replace(/[cq]/g, 'k').replace(/z/g, 's').replace(/ll/g, 'y').replace(/v/g, 'b')
    .replace(/h/g, '').replace(/X/g, 'ch').replace(/(.)\1+/g, '$1').replace(/(?<=..)[sdr]$/, '');
}

export function palabras(texto) {
  return String(texto || '').toLowerCase()
    .replace(/\[[^\]]*\]|\([^)]*\)/g, ' ')
    .replace(/ñ/g, '\u0001').normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\u0001/g, 'ñ')
    .replace(/[’'´`]/g, '').replace(/[^a-z0-9ñ\s]/g, ' ')
    .split(/\s+/).filter(Boolean)
    .map((w) => ({ w, f: fonetica(w) || w, peso: COMUNES.has(w) ? 0.3 : 1 }));
}

function distancia(a, b) {
  const fila = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    let diag = fila[0]; fila[0] = i;
    for (let j = 1; j <= b.length; j++) {
      const t = fila[j];
      fila[j] = Math.min(fila[j] + 1, fila[j - 1] + 1, diag + (a[i - 1] === b[j - 1] ? 0 : 1));
      diag = t;
    }
  }
  return fila[b.length];
}
/** Parecido entre dos palabras (0-1); por debajo de 0,65 no cuentan como la misma. */
function parecido(a, b, memo) {
  if (a === b) return 1;
  const largo = Math.max(a.length, b.length);
  if (largo < 4 || Math.abs(a.length - b.length) > 2) return 0;
  const k = `${a}|${b}`;
  let v = memo.get(k);
  if (v === undefined) { v = 1 - distancia(a, b) / largo; if (v < 0.65) v = 0; memo.set(k, v); }
  return v;
}

/**
 * Mejor tramo común entre lo cantado y la letra (alineación local).
 * Devuelve { puntos, coinciden, nuevas, cobertura, oidas }: palabras que encajan, las que no son del título, qué parte de lo cantado encaja y cuántas se han oído.
 */
export function comparar(cantado, letra, titulo = '') {
  const A = Array.isArray(cantado) ? cantado : palabras(cantado);
  const B = Array.isArray(letra) ? letra : palabras(letra);
  const T = new Set(palabras(titulo).map((p) => p.f));
  const memo = new Map();
  const HUECO = 0.35, DISTINTA = 0.5;
  const nada = { p: 0, n: 0, x: 0, usadas: null };
  let previa = Array(B.length + 1).fill(nada);
  let mejor = nada;
  for (let i = 1; i <= A.length; i++) {
    const fila = [nada];
    for (let j = 1; j <= B.length; j++) {
      const s = parecido(A[i - 1].f, B[j - 1].f, memo);
      const d = previa[j - 1], arriba = previa[j], izq = fila[j - 1];
      let c;
      if (s) {
        const peso = Math.min(A[i - 1].peso, B[j - 1].peso);
        c = { p: d.p + s * peso, n: d.n + 1, x: d.x + (T.has(B[j - 1].f) ? 0 : s * peso) };
      } else c = { p: d.p - DISTINTA, n: d.n, x: d.x };
      if (arriba.p - HUECO > c.p) c = { p: arriba.p - HUECO, n: arriba.n, x: arriba.x };
      if (izq.p - HUECO > c.p) c = { p: izq.p - HUECO, n: izq.n, x: izq.x };
      if (c.p <= 0) c = nada;
      fila.push(c);
      if (c.p > mejor.p) mejor = c;
    }
    previa = fila;
  }
  return { puntos: mejor.p, coinciden: mejor.n, nuevas: mejor.x, cobertura: A.length ? mejor.n / A.length : 0, oidas: A.length };
}

/** Umbrales calibrados con las letras de la biblioteca y errores de reconocimiento simulados. */
export const UMBRAL = { puntos: 2.2, coinciden: 4, nuevas: 1.5 };
/** Escuchas como mucho por intento: si hay duda, se pide cantar un poco más antes de decidir. */
export const MAX_ESCUCHAS = 3;

export function esAcierto(r) {
  return r.puntos >= UMBRAL.puntos && r.coinciden >= UMBRAL.coinciden && r.nuevas >= UMBRAL.nuevas;
}

/** Encaja, pero casi todo son palabras del título. */
export const soloTitulo = (r) => r.puntos >= UMBRAL.puntos && r.nuevas < UMBRAL.nuevas;

/**
 * Decide un intento con todo lo escuchado hasta ahora (un resultado de comparar() por escucha, el mejor de cada una).
 *  - 'acierto': encaja con la letra.
 *  - 'no': se han oído palabras de sobra y casi ninguna encaja (era otra canción), o ya no quedan escuchas.
 *  - 'duda': se ha oído poco o encaja a medias; se pide otro trozo y no gasta el intento.
 */
export function decidir(resultados) {
  if (resultados.some(esAcierto)) return 'acierto';
  if (resultados.length >= MAX_ESCUCHAS) return 'no';
  const oidas = resultados.reduce((n, r) => n + r.oidas, 0);
  const mejor = Math.max(...resultados.map((r) => r.puntos));
  return oidas >= 12 && mejor < 1.25 ? 'no' : 'duda';
}
