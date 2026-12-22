// Selección AUTOMÁTICA del fragmento a partir del audio real de la preview.
//
// No elige posiciones al azar: analiza la señal y busca el tramo más "reconocible" según criterios
// medibles:
//  1. Energía sostenida (los estribillos y drops suelen ser lo más lleno del tema).
//  2. Brillo (energía en agudos: voces, hi-hats). Distingue el estribillo de una intro con solo bajo.
//  3. Estabilidad: penaliza ventanas con silencios o cortes dentro de los segundos que se oirán.
//  4. Entrada de sección: premia empezar justo cuando la energía sube (entrada del estribillo/drop).
//  5. Margen: deja sitio para las ampliaciones de +2 s dentro de la misma parte musical.
//  6. Evita el fundido de entrada y de salida que llevan las previews.
// Al final ajusta el inicio al golpe (transitorio) más cercano para que el fragmento empiece "a tiempo".
//
// El resultado es determinista: el mismo audio da siempre el mismo inicio.
import { CONFIG } from '../config.js';

const HOP = 1024;

function monoSamples(buffer) {
  const n = buffer.length;
  const out = new Float32Array(n);
  const chs = buffer.numberOfChannels;
  for (let c = 0; c < chs; c++) {
    const d = buffer.getChannelData(c);
    for (let i = 0; i < n; i++) out[i] += d[i] / chs;
  }
  return out;
}

function prefix(arr) {
  const p = new Float64Array(arr.length + 1);
  for (let i = 0; i < arr.length; i++) p[i + 1] = p[i] + arr[i];
  return p;
}
const avg = (p, a, b) => (b > a ? (p[b] - p[a]) / (b - a) : 0);

export function analizarFragmento(buffer) {
  const sr = buffer.sampleRate;
  const dur = buffer.duration;
  const total = CONFIG.fragmentSeconds + CONFIG.extraSeconds; // ventana evaluada: fragmento + primera ampliación
  if (dur < total + 2) return { start: 0, score: 0, method: 'auto-corta' };

  const x = monoSamples(buffer);
  const frames = Math.floor(x.length / HOP);
  const rms = new Float32Array(frames);
  const bright = new Float32Array(frames);
  let prev = 0;
  for (let f = 0; f < frames; f++) {
    let s = 0, sd = 0;
    const base = f * HOP;
    for (let i = 0; i < HOP; i++) {
      const v = x[base + i];
      const dv = v - prev; prev = v;
      s += v * v; sd += dv * dv;
    }
    rms[f] = Math.sqrt(s / HOP);
    bright[f] = Math.sqrt(sd / HOP);
  }
  const norm = (a) => { let m = 1e-9; for (const v of a) m = Math.max(m, v); for (let i = 0; i < a.length; i++) a[i] /= m; };
  norm(rms); norm(bright);

  const pr = prefix(rms), pb = prefix(bright);
  const fps = sr / HOP;
  const W = Math.round(total * fps);
  const guard = Math.round(1.2 * fps);
  const first = guard;
  const fullWanted = CONFIG.fragmentSeconds + CONFIG.extraSeconds * CONFIG.maxExtras;
  // Siempre que la preview lo permita, se deja sitio para TODAS las ampliaciones de +2 s.
  const lastConMargen = frames - guard - Math.round(fullWanted * fps);
  const last = lastConMargen > first ? lastConMargen : frames - guard - W;
  const lookback = Math.round(0.6 * fps);
  const blocks = 8;

  let best = { score: -1, f: first };
  for (let f = first; f <= last; f++) {
    const mean = 0.6 * avg(pr, f, f + W) + 0.4 * avg(pb, f, f + W);
    if (mean <= 0) continue;
    // Estabilidad: el bloque más flojo respecto a la media.
    let minBlock = Infinity;
    const bw = Math.floor(W / blocks);
    for (let b = 0; b < blocks; b++) {
      const a = f + b * bw;
      minBlock = Math.min(minBlock, 0.6 * avg(pr, a, a + bw) + 0.4 * avg(pb, a, a + bw));
    }
    const stability = Math.min(1, minBlock / mean);
    // Entrada de sección: cuánto sube la energía respecto a lo anterior.
    const before = f - lookback >= 0 ? avg(pr, f - lookback, f) : avg(pr, 0, f);
    const after = avg(pr, f, f + Math.round(0.6 * fps));
    const rise = Math.max(0, after - before);
    // Margen para ampliaciones.
    const room = Math.min(1, (dur - 1.2 - f / fps) / fullWanted);
    const roomFactor = 0.8 + 0.2 * room;
    const score = mean * (0.55 + 0.45 * stability) * roomFactor * (1 + 0.6 * rise);
    if (score > best.score) best = { score, f };
  }

  // Ajuste al transitorio más cercano (±150 ms).
  const snap = Math.round(0.15 * fps);
  let bestOnset = best.f, bestVal = -Infinity;
  for (let f = Math.max(1, best.f - snap); f <= Math.min(frames - 1, best.f + snap); f++) {
    const onset = Math.max(0, bright[f] - bright[f - 1]) + 0.5 * Math.max(0, rms[f] - rms[f - 1]);
    if (onset > bestVal) { bestVal = onset; bestOnset = f; }
  }
  const start = Math.max(0, bestOnset / fps - 0.02);
  return { start: Math.round(start * 1000) / 1000, score: best.score, method: 'auto' };
}
