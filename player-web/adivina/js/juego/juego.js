// Lógica de la partida: rondas, fragmentos, ampliaciones, respuestas y revelado.
// No toca el DOM: avisa a la interfaz mediante callbacks.
import { CONFIG } from '../config.js';
import { Selector } from './selector.js';
import { Pistas } from './pistas.js';
import { mismaCancion } from '../biblioteca/biblioteca.js';
import { obtenerPista } from '../fuentes/deezer.js';
import { analizarFragmento } from '../audio/analisis-fragmento.js';

const CACHE_VERSION = 'frag-v3'; // cambia cuando cambia la duración del fragmento o el análisis

function leerCache(id) {
  try { const v = localStorage.getItem(`${CACHE_VERSION}:${id}`); return v == null ? null : Number(v); } catch { return null; }
}
function guardarCache(id, inicio) {
  try { localStorage.setItem(`${CACHE_VERSION}:${id}`, String(inicio)); } catch { /* sin almacenamiento */ }
}

export class Juego {
  constructor({ canciones, todas, motor, efectos, eventos, requisito }) {
    this.requisito = requisito; // opcional: async (cancion) => dato necesario para jugarla (p. ej. la letra); si falla, se descarta
    this.canciones = canciones; // las que pueden sonar (toda la biblioteca o solo las de un artista)
    this.todas = todas || canciones; // las que se pueden elegir como respuesta
    this.motor = motor;
    this.efectos = efectos;
    this.ev = eventos; // { onRonda, onProgreso, onFinFragmento, onAcierto, onFallo, onRevelar, onAviso, onError, onCargando }
    this.selector = new Selector(canciones);
    this.pistas = new Pistas();
    this.ronda = 0;
    this.actual = null;
    this.extras = 0;
    this.estado = 'inicio';
    this._proxima = null;
  }

  get vuelta() { return this.selector.vuelta; }
  get duracionFragmento() { return CONFIG.fragmentSeconds + CONFIG.extraSeconds * this.extras; }
  get resuelta() { return this.estado === 'acertada' || this.estado === 'revelada'; }

  /** Prepara (descarga + analiza) la siguiente canción disponible. */
  async _preparar() {
    let fallosRed = 0;
    for (let intentos = 0; intentos < 25; intentos++) {
      if (this.cancelado) throw new Error('Partida terminada');
      const forzada = this._forzada; // al continuar una partida guardada, primero la canción que estaba sonando
      const { cancion, nuevaVuelta } = forzada ? { cancion: forzada, nuevaVuelta: false } : this.selector.siguiente();
      if (!cancion) throw new Error('No hay canciones con audio disponible');
      try {
        const extra = this.requisito ? await this.requisito(cancion) : null;
        const info = await obtenerPista(cancion.fuente.deezerId);
        const buffer = await this.motor.load(info.preview);
        const fragmento = this._calcularFragmento(cancion, buffer);
        this._forzada = null;
        return { cancion, extra, info, buffer, fragmento, nuevaVuelta, foto: this.selector.foto() };
      } catch (err) {
        if (err.red) {
          // Problema de conexión: la canción se devuelve a la lista (no es culpa suya).
          if (!forzada) this.selector.devolver(cancion);
          console.warn(`[juego] conexión: ${err.message}`);
          if (++fallosRed >= 2) throw new Error(`${err.message}. Comprueba internet${CONFIG.usarIntermediario ? ' y que la ventana del servidor sigue abierta' : ''}.`);
          await new Promise((r) => setTimeout(r, 800));
        } else {
          console.warn(`[juego] "${cancion.titulo}" no disponible ahora: ${err.message}`);
          this._forzada = null;
          this.selector.marcarNoDisponible(cancion);
        }
      }
    }
    throw new Error('No se pudo preparar ninguna canción. Comprueba la conexión a internet.');
  }

  /** Datos para guardar la partida en curso (solo tras empezar la primera ronda). */
  foto() {
    return {
      ronda: this.ronda, cancion: this.actual.cancion.id, resuelta: this.resuelta, extras: this.extras,
      pistas: [...this.pistas.usadas], selector: this.actual.foto,
    };
  }
  /** Prepara el juego para seguir donde se quedó. Se llama antes de iniciar(). */
  restaurar(f) {
    this.selector.restaurar(f.selector);
    this.ronda = f.resuelta ? f.ronda : f.ronda - 1;
    if (!f.resuelta) this._forzada = this.canciones.find((c) => c.id === f.cancion) || null;
  }

  /** Detiene la partida: lo que estuviera cargando ya no tocará la pantalla. */
  cancelar() {
    this.cancelado = true;
    this.motor.stop();
  }

  _calcularFragmento(cancion, buffer) {
    const dur = CONFIG.fragmentSeconds;
    let inicio = cancion.fragmento?.inicio;
    let metodo = 'manual';
    if (typeof inicio !== 'number') {
      const cache = leerCache(cancion.fuente.deezerId);
      if (cache != null && Number.isFinite(cache)) { inicio = cache; metodo = 'auto'; }
      else {
        inicio = analizarFragmento(buffer).start;
        metodo = 'auto';
        guardarCache(cancion.fuente.deezerId, inicio);
      }
    }
    inicio = Math.max(0, Math.min(inicio, buffer.duration - dur));
    let inicioAmpliacion = cancion.fragmento?.inicioAmpliacion;
    if (typeof inicioAmpliacion !== 'number') inicioAmpliacion = inicio + dur;
    return { inicio, duracion: dur, inicioAmpliacion, metodo };
  }

  /** Número máximo de ampliaciones que caben en la preview. */
  get maxExtras() {
    if (!this.actual) return 0;
    const { buffer, fragmento } = this.actual;
    const disponible = buffer.duration - fragmento.inicioAmpliacion - 0.05;
    return Math.max(0, Math.min(CONFIG.maxExtras, Math.floor(disponible / CONFIG.extraSeconds)));
  }

  _segmentos() {
    const { inicio, duracion, inicioAmpliacion } = this.actual.fragmento;
    const extra = CONFIG.extraSeconds * this.extras;
    if (!extra) return [{ offset: inicio, duration: duracion }];
    if (Math.abs(inicioAmpliacion - (inicio + duracion)) < 0.001) return [{ offset: inicio, duration: duracion + extra }];
    return [{ offset: inicio, duration: duracion }, { offset: inicioAmpliacion, duration: extra }];
  }

  async iniciar() {
    this.ev.onCargando?.(true);
    this._proxima = this._preparar();
    await this.siguiente();
  }

  async siguiente() {
    if (this._cargando) return this._cargando; // evita dos cambios de ronda a la vez
    this._cargando = this._siguiente().finally(() => { this._cargando = null; });
    return this._cargando;
  }

  async _siguiente() {
    this.motor.stop();
    this.ev.onCargando?.(true);
    this.estado = 'cargando';
    let preparada;
    try {
      preparada = await (this._proxima || this._preparar());
    } catch (err) {
      this._proxima = null;
      if (this.cancelado) return;
      this.estado = 'error';
      this.ev.onError?.(err.message);
      return;
    }
    this._proxima = null;
    if (this.cancelado) return;
    this.ronda += 1;
    this.actual = preparada;
    this.extras = 0;
    this.pistas.reiniciar();
    this.estado = 'jugando';
    this.ev.onCargando?.(false);
    if (preparada.nuevaVuelta) {
      this.ev.onAviso?.(`¡Habéis escuchado todas las canciones! Empieza la vuelta ${this.vuelta}.`);
    }
    this.efectos.ronda();
    this.ev.onRonda?.(this);
    // Precarga de la siguiente para que el cambio de ronda sea instantáneo.
    this._proxima = this._preparar();
    this._proxima.catch(() => { /* se gestiona al usarla */ });
  }

  reproducirFragmento() {
    if (!this.actual || this.resuelta) return;
    const total = this.duracionFragmento;
    this.motor.playSegments(this.actual.buffer, this._segmentos(), {
      onProgress: (t) => this.ev.onProgreso?.(t, total),
      onEnd: () => this.ev.onFinFragmento?.(),
    });
  }

  ampliar() {
    if (!this.actual || this.resuelta || this.extras >= this.maxExtras) return false;
    this.extras += 1;
    this.reproducirFragmento();
    return true;
  }

  usarPista(id) {
    if (!this.actual) return null;
    this.pistas.usar(id);
    this.efectos.pista();
    return this.pistas.valor(id, this.actual.cancion, this.actual.info);
  }

  responder(cancionId) {
    if (!this.actual || this.resuelta) return null;
    const elegida = this.todas.find((c) => c.id === cancionId);
    if (elegida && mismaCancion(elegida, this.actual.cancion)) { // original y remix valen igual
      this.estado = 'acertada';
      this.motor.stop();
      this.efectos.acierto();
      this.ev.onAcierto?.(this.actual);
      return true;
    }
    this.efectos.error();
    this.ev.onFallo?.();
    return false;
  }

  revelar() {
    if (!this.actual || this.resuelta) return;
    this.estado = 'revelada';
    this.motor.stop();
    this.efectos.revelar();
    this.ev.onRevelar?.(this.actual);
  }

  /** Reproduce la preview completa (30 s) de la canción actual: alternativa cuando YouTube no está disponible. */
  reproducirPreviewCompleta({ onProgress, onEnd } = {}) {
    if (!this.actual) return;
    const total = this.actual.buffer.duration;
    this.motor.play(this.actual.buffer, 0, null, {
      fade: 0.3,
      onProgress: (t) => onProgress?.(t, total),
      onEnd,
    });
  }

  detenerAudio() { this.motor.stop(); }
}
