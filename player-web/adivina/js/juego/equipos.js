// Reglas del modo Por equipos. No toca el DOM ni el audio.
//  - Turnos alternos: equipo 1, equipo 2, equipo 1… (siempre empieza el equipo 1).
//  - 10 temas por equipo (menos si la biblioteca elegida no da para tantos).
//  - Acierto en tu turno: 3 puntos con 1 s; cada ampliación de +2 s resta 1 (mínimo 1).
//  - Si el equipo falla o pasa, el otro tiene un único intento de robo que vale 1 punto.
//  - Fallar nunca resta puntos.

export const PUNTOS_MAX = 3;
export const PUNTOS_ROBO = 1;
export const TEMAS_POR_EQUIPO = 10;

export class PartidaEquipos {
  /** Temas por equipo según las canciones disponibles (sin repetir dentro de la partida). */
  static temasPorEquipo(totalCanciones) {
    return Math.max(1, Math.min(TEMAS_POR_EQUIPO, Math.floor(totalCanciones / 2)));
  }

  constructor({ jugadores = ['', ''], totalCanciones }) {
    this.jugadores = jugadores.map((j) => (j || '').trim());
    this.porEquipo = PartidaEquipos.temasPorEquipo(totalCanciones);
    this.puntos = [0, 0];
    this.aciertos = [0, 0];
    this.robos = [0, 0];
    this._reiniciarTemas();
  }

  _reiniciarTemas() {
    this.tema = 0; // tema en juego (empieza en 1 al sonar el primero)
    this.fase = 'espera'; // espera | turno | robo | resuelto
    this.resultados = [Array(this.porEquipo).fill(null), Array(this.porEquipo).fill(null)]; // ok | robada | nadie
  }

  static desde(datos) {
    return Object.assign(new PartidaEquipos({ totalCanciones: 2 }), datos);
  }

  get totalTemas() { return this.porEquipo * 2; }
  get turno() { return (this.tema - 1) % 2; } // equipo dueño del tema actual
  get resuelto() { return this.fase === 'resuelto'; }
  get ultimoTema() { return this.tema >= this.totalTemas; }

  nombre(i) { return `Equipo ${i + 1}`; }
  indiceTurno() { return Math.floor((this.tema - 1) / 2); }
  equipoQueJuega() { return this.fase === 'robo' ? 1 - this.turno : this.turno; }
  valorActual(extras) { return Math.max(1, PUNTOS_MAX - extras); }

  nuevoTema() {
    this.tema += 1;
    this.fase = 'turno';
  }

  pasarARobo() {
    if (this.fase === 'turno') this.fase = 'robo';
  }

  /** Registra un acierto y devuelve { equipo, puntos, robado }. */
  acierto(extras) {
    const robado = this.fase === 'robo';
    const equipo = this.equipoQueJuega();
    const puntos = robado ? PUNTOS_ROBO : this.valorActual(extras);
    this.puntos[equipo] += puntos;
    if (robado) this.robos[equipo] += 1; else this.aciertos[equipo] += 1;
    this.resultados[this.turno][this.indiceTurno()] = robado ? 'robada' : 'ok';
    this.fase = 'resuelto';
    return { equipo, puntos, robado };
  }

  /** Nadie la acierta: no suma nadie. */
  nadie() {
    if (this.resuelto) return;
    this.resultados[this.turno][this.indiceTurno()] = 'nadie';
    this.fase = 'resuelto';
  }

  revancha({ mantenerPuntos }) {
    if (!mantenerPuntos) { this.puntos = [0, 0]; this.aciertos = [0, 0]; this.robos = [0, 0]; }
    this._reiniciarTemas();
  }
}
