// Sonidos propios del juego, sintetizados en el navegador (sin archivos externos).
// Pasan por un nodo propio, no por el motor de música, para no cortar la canción.

export class Efectos {
  constructor(motor) {
    this.motor = motor;
    this.enabled = true;
  }

  _out() {
    const ctx = this.motor.ensure();
    const g = ctx.createGain();
    g.gain.value = 0.22;
    g.connect(ctx.destination);
    return { ctx, out: g };
  }

  _tone(ctx, out, { freq, start, dur, type = 'sine', vol = 1, slideTo }) {
    const o = ctx.createOscillator();
    const g = ctx.createGain();
    o.type = type;
    o.frequency.setValueAtTime(freq, start);
    if (slideTo) o.frequency.exponentialRampToValueAtTime(slideTo, start + dur);
    g.gain.setValueAtTime(0.0001, start);
    g.gain.exponentialRampToValueAtTime(vol, start + 0.012);
    g.gain.exponentialRampToValueAtTime(0.0001, start + dur);
    o.connect(g).connect(out);
    o.start(start);
    o.stop(start + dur + 0.02);
  }

  /** Acierto: arpegio mayor ascendente brillante. */
  acierto() {
    if (!this.enabled) return;
    const { ctx, out } = this._out();
    const t = ctx.currentTime + 0.02;
    [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
      this._tone(ctx, out, { freq: f, start: t + i * 0.085, dur: 0.32, type: 'triangle', vol: 0.9 });
      this._tone(ctx, out, { freq: f * 2, start: t + i * 0.085, dur: 0.18, type: 'sine', vol: 0.25 });
    });
  }

  /** Error: dos notas graves descendentes, discretas. */
  error() {
    if (!this.enabled) return;
    const { ctx, out } = this._out();
    const t = ctx.currentTime + 0.02;
    this._tone(ctx, out, { freq: 220, start: t, dur: 0.16, type: 'square', vol: 0.18 });
    this._tone(ctx, out, { freq: 174.6, start: t + 0.14, dur: 0.24, type: 'square', vol: 0.16 });
  }

  /** Cambio de ronda: barrido suave hacia arriba. */
  ronda() {
    if (!this.enabled) return;
    const { ctx, out } = this._out();
    const t = ctx.currentTime + 0.02;
    this._tone(ctx, out, { freq: 260, slideTo: 880, start: t, dur: 0.28, type: 'sine', vol: 0.5 });
    this._tone(ctx, out, { freq: 1318.5, start: t + 0.22, dur: 0.22, type: 'triangle', vol: 0.35 });
  }

  /** Revelar: acorde suave. */
  revelar() {
    if (!this.enabled) return;
    const { ctx, out } = this._out();
    const t = ctx.currentTime + 0.02;
    [392, 493.88, 587.33].forEach((f) => this._tone(ctx, out, { freq: f, start: t, dur: 0.6, type: 'sine', vol: 0.4 }));
  }

  /** Pista: pequeño "tic". */
  pista() {
    if (!this.enabled) return;
    const { ctx, out } = this._out();
    const t = ctx.currentTime + 0.01;
    this._tone(ctx, out, { freq: 1200, start: t, dur: 0.09, type: 'sine', vol: 0.4 });
  }
}
