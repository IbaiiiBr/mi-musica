// Visualizador circular alrededor del botón de reproducir.
// Con música: barras según el espectro real (AnalyserNode). En reposo: respiración suave.
// También informa del nivel general (0-1) para que el fondo "respire" con la música.
export class Visualizador {
  constructor(canvas, motor, { onNivel } = {}) {
    this.canvas = canvas;
    this.ctx = canvas.getContext('2d');
    this.motor = motor;
    this.onNivel = onNivel;
    this.datos = new Uint8Array(128);
    this.suave = new Float32Array(64);
    this.nivel = 0;
    this._ultimoNivel = -1;
    this._loop = this._loop.bind(this);
    this._ajustarTamano();
    requestAnimationFrame(this._loop);
  }

  _ajustarTamano() {
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.round(this.canvas.clientWidth * dpr), h = Math.round(this.canvas.clientHeight * dpr);
    if (w && h && (this.canvas.width !== w || this.canvas.height !== h)) { this.canvas.width = w; this.canvas.height = h; }
  }

  _loop(ts) {
    requestAnimationFrame(this._loop);
    const sonando = this.motor.isPlaying && this.motor.analyser;
    if (sonando) this.motor.readBands(this.datos);

    // Nivel general (para el ambiente), suavizado.
    let objetivoNivel = 0;
    if (sonando) { let s = 0; for (let i = 2; i < 40; i++) s += this.datos[i]; objetivoNivel = Math.min(1, s / (38 * 255) * 1.5); }
    this.nivel += (objetivoNivel - this.nivel) * (objetivoNivel > this.nivel ? 0.35 : 0.06);
    const redondeado = Math.round(this.nivel * 50) / 50;
    if (redondeado !== this._ultimoNivel) { this._ultimoNivel = redondeado; this.onNivel?.(redondeado); }

    if (!this.canvas.offsetParent) return; // oculto (pantalla de resultado): no dibuja
    this._ajustarTamano();
    const { ctx, canvas } = this;
    const w = canvas.width, h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const n = this.suave.length;
    const cx = w / 2, cy = h / 2;
    const r0 = Math.min(w, h) * 0.215;
    const maxLen = Math.min(w, h) * 0.2;
    ctx.lineWidth = Math.max(3, w * 0.008);
    ctx.lineCap = 'round';
    for (let i = 0; i < n; i++) {
      // espejo para que el anillo sea simétrico
      const idx = i < n / 2 ? i : n - 1 - i;
      let objetivo;
      if (sonando) objetivo = Math.pow(this.datos[Math.floor(idx * 1.6) + 2] / 255, 1.4);
      else objetivo = 0.06 + 0.04 * Math.sin(ts / 700 + i * 0.5);
      this.suave[i] += (objetivo - this.suave[i]) * (sonando ? 0.45 : 0.08);
      const len = 4 + this.suave[i] * maxLen;
      const a = (i / n) * Math.PI * 2 - Math.PI / 2;
      const x1 = cx + Math.cos(a) * r0, y1 = cy + Math.sin(a) * r0;
      const x2 = cx + Math.cos(a) * (r0 + len), y2 = cy + Math.sin(a) * (r0 + len);
      // Neón: cian en la mitad superior que se funde a fucsia en la inferior.
      const mezcla = (1 - Math.cos(a + Math.PI / 2)) / 2;
      const rgb = `${Math.round(24 + 231 * mezcla)},${Math.round(240 - 197 * mezcla)},${Math.round(255 - 41 * mezcla)}`;
      ctx.strokeStyle = sonando ? `rgba(${rgb},${0.4 + this.suave[i] * 0.6})` : 'rgba(255,233,251,0.10)';
      ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2); ctx.stroke();
    }
  }
}
