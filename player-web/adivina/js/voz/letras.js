// Letras desde LRCLIB (https://lrclib.net), una base abierta y sin clave.
// Se consultan al jugar solo para comparar: no se muestran, ni se guardan, ni se suben al proyecto.
import { normalizar } from '../busqueda/normalizar.js';
import { fetchConLimite, ErrorRed } from '../fuentes/deezer.js';

const memoria = new Map();
const base = (t) => normalizar(String(t).replace(/[([].*?[)\]]/g, ' ')).replace(/\bremix\b/g, ' ').replace(/\s+/g, ' ').trim();

async function pedir(params) {
  const res = await fetchConLimite(`https://lrclib.net/api/search?${new URLSearchParams(params)}`, 9000, { headers: { 'Lrclib-Client': 'AdivinaElTema v1.0' } });
  if (!res.ok) throw new ErrorRed('No se pudo consultar la letra');
  return res.json();
}

/** Letras candidatas de una canción (hasta 3 versiones), o [] si no hay ninguna. */
export async function obtenerLetras(cancion) {
  if (memoria.has(cancion.id)) return memoria.get(cancion.id);
  const titulo = cancion.titulo.replace(/[([].*?[)\]]/g, ' ').replace(/\s+/g, ' ').trim() || cancion.titulo;
  const t = base(cancion.titulo);
  const artistas = cancion.artistas.map((a) => normalizar(a).split(' y ')[0]);
  const vale = (h) => h.plainLyrics && normalizar(h.trackName).includes(t)
    && artistas.some((a) => normalizar(`${h.artistName} ${h.trackName}`).includes(a));
  let lista = [];
  for (const p of [{ track_name: titulo, artist_name: cancion.artistas[0] }, { q: `${titulo} ${cancion.artistas[0]}` }, { q: `${titulo} ${cancion.artistas.at(-1)}` }]) {
    lista = (await pedir(p)).filter(vale);
    if (lista.length) break;
  }
  const letras = [...new Set(lista.map((h) => h.plainLyrics))].slice(0, 3);
  memoria.set(cancion.id, letras);
  return letras;
}
