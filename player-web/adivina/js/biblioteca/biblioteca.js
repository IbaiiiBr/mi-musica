// Carga y validación de la biblioteca musical (data/canciones.json).
// Una canción solo entra en juego si tiene los datos mínimos y una fuente de audio (deezerId).
import { CONFIG } from '../config.js';
import { normalizar } from '../busqueda/normalizar.js';

export const GENEROS = {
  RC: 'Reguetón clásico',
  RM: 'Reguetón / urbano moderno',
  TL: 'Trap latino',
  TE: 'Trap español',
  DE: 'Drill español',
};

// Otros nombres con los que se busca a un artista (clave: nombre normalizado de la biblioteca).
const ALIAS = { jhayco: 'jhay cortez' };

/** Época derivada del año, usada para mezclar la selección. */
export function epoca(year) {
  if (year < 2010) return 'clasico';
  if (year < 2019) return '2010s';
  return 'reciente';
}

const tituloBase = (c) => normalizar(c.titulo).replace(/\bremix\b/g, ' ').replace(/\s+/g, ' ').trim();

/** True si son la misma canción o su original/remix: mismo título sin "remix" y algún artista en común. */
export function mismaCancion(a, b) {
  if (a.id === b.id) return true;
  return tituloBase(a) === tituloBase(b) && a._artistaKeys.some((k) => b._artistaKeys.includes(k));
}

/**
 * Artistas con al menos `minimo` canciones, contando colaboraciones.
 * Devuelve [{ key, nombre, total }] ordenado de más a menos canciones.
 */
export function artistasDestacados(canciones, minimo = 10) {
  const mapa = new Map();
  for (const c of canciones) {
    c._artistaKeys.forEach((key, i) => {
      if (!mapa.has(key)) mapa.set(key, { key, nombre: c.artistas[i], ids: new Set() });
      mapa.get(key).ids.add(c.id);
    });
  }
  return [...mapa.values()]
    .map(({ key, nombre, ids }) => ({ key, nombre, total: ids.size }))
    .filter((a) => a.total >= minimo)
    .sort((a, b) => b.total - a.total || a.nombre.localeCompare(b.nombre, 'es'));
}

/** Canciones en las que aparece el artista (también como invitado). */
export function cancionesDeArtista(canciones, key) {
  return canciones.filter((c) => c._artistaKeys.includes(key));
}

function validar(c, i) {
  const errores = [];
  if (!c.id) errores.push('falta id');
  if (!c.titulo) errores.push('falta titulo');
  if (!Array.isArray(c.artistas) || !c.artistas.length) errores.push('faltan artistas');
  if (!Number.isInteger(c.anio)) errores.push('falta anio');
  if (!GENEROS[c.genero]) errores.push(`genero desconocido "${c.genero}"`);
  if (!c.fuente || !c.fuente.deezerId) errores.push('sin fuente de audio (fuente.deezerId)');
  if (errores.length) console.warn(`[biblioteca] Canción #${i} (${c.titulo || c.id}) descartada: ${errores.join(', ')}`);
  return errores.length === 0;
}

export async function cargarBiblioteca() {
  const res = await fetch(CONFIG.libraryUrl, { cache: 'no-store' });
  if (!res.ok) throw new Error('No se pudo cargar la biblioteca de canciones');
  const data = await res.json();
  const lista = (data.canciones || []).filter((c) => c.activa !== false).filter(validar);
  const vistos = new Set();
  const canciones = [];
  for (const c of lista) {
    if (vistos.has(c.id)) { console.warn(`[biblioteca] id duplicado: ${c.id}`); continue; }
    vistos.add(c.id);
    canciones.push({
      ...c,
      epoca: epoca(c.anio),
      artistasTexto: c.artistas.join(', '),
      _tituloN: normalizar(c.titulo),
      _artistasN: c.artistas.map((a) => { const n = normalizar(a); return ALIAS[n] ? `${n} ${ALIAS[n]}` : n; }),
      _artistaKeys: c.artistas.map((a) => normalizar(a).replace(/\s/g, '')),
    });
  }
  return canciones;
}
