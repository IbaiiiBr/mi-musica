// Cuenta atrás del modo Por equipos. No toca el DOM.
// Suma el tiempo a trozos: si el móvil se bloquea o se cambia de app, el reloj se queda en pausa.
export class Reloj {
  constructor({ onCambio, onFin }) {
    this.onCambio = onCambio; // (restan, total)
    this.onFin = onFin;
    this.total = 0;
    this.restan = 0;
    this._timer = 0;
  }

  get enMarcha() { return !!this._timer; }

  iniciar(total, restan = total) {
    this.parar();
    this.total = total;
    this.restan = Math.max(1, Math.min(restan, total));
    this._ultimo = performance.now();
    this._timer = setInterval(() => this._tic(), 250);
    this.onCambio(this.restan, this.total);
  }

  /** Se detiene mientras el juego escucha: cantar no gasta tiempo. */
  pausar() { this.parar(); }
  reanudar() { if (this.restan > 0 && !this.enMarcha) this.iniciar(this.total, this.restan); }

  parar() { clearInterval(this._timer); this._timer = 0; }

  _tic() {
    const ahora = performance.now();
    const paso = (ahora - this._ultimo) / 1000;
    this._ultimo = ahora;
    if (document.hidden || paso > 3) return; // en segundo plano no corre
    this.restan = Math.max(0, this.restan - paso);
    this.onCambio(this.restan, this.total);
    if (this.restan <= 0) { this.parar(); this.onFin(); }
  }
}
