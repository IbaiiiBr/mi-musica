// Pistas opcionales (sin penalización). Cada una se revela de forma independiente.
export const TIPOS_PISTA = [
  { id: 'artista', etiqueta: 'Artista', icono: 'mic' },
  { id: 'portada', etiqueta: 'Portada', icono: 'image' },
  { id: 'anio', etiqueta: 'Año', icono: 'calendar' },
  { id: 'letra', etiqueta: 'Primera letra', icono: 'type' },
];

export function primeraLetra(titulo) {
  const m = String(titulo).normalize('NFD').replace(/[̀-ͯ]/g, '').match(/[A-Za-z0-9Ññ]/);
  return m ? m[0].toUpperCase() : '?';
}

export class Pistas {
  constructor() { this.usadas = new Set(); }
  reiniciar() { this.usadas.clear(); }
  usar(id) { this.usadas.add(id); }
  usada(id) { return this.usadas.has(id); }

  valor(id, cancion, extra) {
    switch (id) {
      case 'artista': return cancion.artistasTexto;
      case 'portada': return extra?.portada || null;
      case 'anio': return String(cancion.anio);
      case 'letra': return primeraLetra(cancion.titulo);
      default: return null;
    }
  }
}
