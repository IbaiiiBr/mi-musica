// Motor de audio basado en Web Audio API.
// - Reproduce fragmentos con precisión de muestra: source.start(cuando, offset, duración).
// - Garantiza que nunca suenan dos cosas a la vez: cualquier reproducción nueva detiene la anterior.
// - Expone un AnalyserNode para los efectos visuales.
import { CONFIG } from '../config.js';
import { fetchConLimite, ErrorRed } from '../fuentes/deezer.js';

export class MotorAudio {
  constructor() {
    this.ctx = null;
    this.analyser = null;
    this.master = null;
    this.current = null; // { source, gain, startedAt, offset, duration, onEnd }
    this._raf = 0;
  }

  /** Crea el AudioContext (debe llamarse tras un gesto del usuario la primera vez). */
  ensure() {
    if (!this.ctx) {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      this.ctx = new Ctx();
      this.master = this.ctx.createGain();
      this.analyser = this.ctx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.72;
      this.master.connect(this.analyser);
      this.analyser.connect(this.ctx.destination);
    }
    if (this.ctx.state !== 'running') // en iPhone también puede quedar 'interrupted'
      this.ctx.resume();
    return this.ctx;
  }

  /** Descarga y decodifica un audio. Lanza error si no se puede. */
  async load(url) {
    const ctx = this.ensure();
    const res = await fetchConLimite(url, CONFIG.audioTimeoutMs, { cache: 'no-store' });
    if (res.status >= 500) throw new ErrorRed(`Audio no disponible (${res.status})`);
    if (!res.ok) throw new Error(`Audio no disponible (${res.status})`);
    let data;
    try { data = await res.arrayBuffer(); } catch { throw new ErrorRed('Descarga del audio interrumpida'); }
    return await ctx.decodeAudioData(data);
  }

  get isPlaying() { return !!this.current; }

  /**
   * Reproduce [offset, offset+duration) del buffer y se detiene sola.
   * onProgress(segundosTranscurridos) se llama en cada frame; onEnd() al terminar.
   */
  play(buffer, offset, duration, opts = {}) {
    const maxDur = Math.max(0, buffer.duration - offset);
    const dur = duration == null ? maxDur : Math.min(duration, maxDur);
    return this.playSegments(buffer, [{ offset, duration: dur }], opts);
  }

  /**
   * Reproduce varios tramos del buffer uno detrás de otro, sin huecos (programados en el reloj de audio).
   * La duración total es exactamente la suma de los tramos.
   */
  playSegments(buffer, segments, { onProgress, onEnd, fade = CONFIG.clickFade } = {}) {
    const ctx = this.ensure();
    this.stop();
    const gain = ctx.createGain();
    gain.connect(this.master);
    const t0 = ctx.currentTime + 0.03; // pequeño margen para programar con precisión
    let t = t0;
    const sources = [];
    for (const seg of segments) {
      const d = Math.min(seg.duration, Math.max(0, buffer.duration - seg.offset));
      if (d <= 0) continue;
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      const g = ctx.createGain();
      const f = Math.min(fade, d / 4);
      g.gain.setValueAtTime(0, t);
      g.gain.linearRampToValueAtTime(1, t + f);
      g.gain.setValueAtTime(1, t + d - f);
      g.gain.linearRampToValueAtTime(0, t + d);
      src.connect(g).connect(gain);
      src.start(t, seg.offset, d);
      sources.push(src);
      t += d;
    }
    const dur = t - t0;
    if (!sources.length) { onEnd?.(); return null; }
    const source = sources[sources.length - 1];
    const entry = { source, sources, gain, t0, duration: dur, onEnd };
    this.current = entry;
    source.onended = () => {
      if (this.current === entry) {
        this.current = null;
        cancelAnimationFrame(this._raf);
        onProgress?.(dur);
        onEnd?.();
      }
    };
    const tick = () => {
      if (this.current !== entry) return;
      const elapsed = Math.min(dur, Math.max(0, ctx.currentTime - t0));
      onProgress?.(elapsed);
      this._raf = requestAnimationFrame(tick);
    };
    this._raf = requestAnimationFrame(tick);
    return entry;
  }

  /** Detiene lo que esté sonando (sin llamar a onEnd). */
  stop() {
    cancelAnimationFrame(this._raf);
    const cur = this.current;
    this.current = null;
    if (cur) {
      try {
        const now = this.ctx.currentTime;
        cur.gain.gain.cancelScheduledValues(now);
        cur.gain.gain.setValueAtTime(cur.gain.gain.value, now);
        cur.gain.gain.linearRampToValueAtTime(0, now + 0.015);
        for (const s of cur.sources) { s.onended = null; try { s.stop(now + 0.02); } catch { /* no iniciado */ } }
      } catch { /* ya detenido */ }
    }
  }

  /** Nivel de energía actual (0-1) y bandas de frecuencia para visualizaciones. */
  readBands(target) {
    if (!this.analyser) return null;
    this.analyser.getByteFrequencyData(target);
    return target;
  }
}
