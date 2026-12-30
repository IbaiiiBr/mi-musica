// Búsqueda con autocompletado sobre la biblioteca.
// Acepta escritura parcial, sin tildes, en cualquier orden, y también por artista.
import { normalizar } from './normalizar.js';

// Palabras de unión al buscar varios artistas: «Bad Bunny y Anuel», «Ozuna x Darell», «Feat. Farruko»…
const CONECTORES = new Set(['y', 'e', 'x', 'con', 'ft', 'feat', 'featuring', 'and']);

/** Devuelve TODAS las canciones que encajan (sin límite): al buscar un artista tiene que salir su lista completa. */
export function buscar(canciones, consulta, max = Infinity) {
  const q = normalizar(consulta);
  if (!q) return [];
  const palabras = q.split(' ');
  // Los conectores no son obligatorios, salvo que la búsqueda sea solo eso.
  const utiles = palabras.filter((t) => !CONECTORES.has(t));
  const tokens = utiles.length ? utiles : palabras;
  const resultados = [];
  for (const c of canciones) {
    const titulo = c._tituloN;
    const artistas = c._artistasN.join(' ');
    const palabrasT = titulo.split(' ');
    const palabrasA = artistas.split(' ');
    let score = 0;
    let ok = true;
    for (const t of tokens) {
      let s = 0;
      if (palabrasT.some((w) => w.startsWith(t))) s = 3;
      else if (titulo.includes(t)) s = 2;
      else if (palabrasA.some((w) => w.startsWith(t))) s = 1.5;
      else if (artistas.includes(t)) s = 1;
      if (!s) { ok = false; break; }
      score += s;
    }
    if (!ok) continue;
    // Si todo lo escrito son artistas de la canción, va por delante de las coincidencias sueltas en el título.
    if (tokens.every((t) => palabrasA.some((w) => w.startsWith(t)))) score += 4;
    if (titulo === q) score += 10;
    else if (titulo.startsWith(q)) score += 6;
    else if (titulo.replace(/\s/g, '').startsWith(q.replace(/\s/g, ''))) score += 4;
    resultados.push({ c, score });
  }
  resultados.sort((a, b) => b.score - a.score || a.c.titulo.localeCompare(b.c.titulo, 'es'));
  return resultados.slice(0, max).map((r) => r.c);
}
