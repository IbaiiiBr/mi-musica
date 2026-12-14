/*
 * Motor de reproduccion.
 *  - Dos "platos" (reproductores de YouTube). Uno suena y el otro prepara la siguiente.
 *  - Modo normal: al acabar una cancion empieza la siguiente desde el principio, sin huecos.
 *  - Modo mezclas: usa la estructura de la cancion (letra sincronizada) para salir cuando
 *    termina la voz y entrar en la siguiente justo antes de que empiece a cantar,
 *    solapando las dos con un fundido de potencia constante.
 * En modo prueba (?test=1) todo va silenciado.
 */
(function () {
  const TEST = new URLSearchParams(location.search).has("test");
  const TICK_MS = 100;

  const NATIVE = () => !!(window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.native);
  const events = [];
  // Registro persistente (sobrevive a cerrar la app) para diagnosticar las pruebas en el iPhone.
  const LOG_KEY = "mimusica.log";
  function log(type, data) {
    const e = { t: Math.round(performance.now()), at: new Date().toLocaleTimeString("es-ES"), type, ...data };
    events.push(e);
    try {
      const stored = JSON.parse(localStorage.getItem(LOG_KEY) || "[]");
      stored.push(e);
      localStorage.setItem(LOG_KEY, JSON.stringify(stored.slice(-300)));
    } catch (_) { /* almacenamiento lleno o no disponible */ }
    const el = document.getElementById("log");
    if (el) el.textContent = events.slice(-40).map(x => JSON.stringify(x)).join("\n");
  }

  function loadYouTubeApi() {
    return new Promise(resolve => {
      if (window.YT && window.YT.Player) return resolve();
      window.onYouTubeIframeAPIReady = resolve;
      const s = document.createElement("script");
      s.src = "https://www.youtube.com/iframe_api";
      document.head.appendChild(s);
    });
  }

  function makeDeck(elementId) {
    return new Promise(resolve => {
      const deck = { id: elementId, song: null, volume: 100, player: null };
      deck.player = new YT.Player(elementId, {
        width: 200, height: 200,
        playerVars: { playsinline: 1, controls: 0, disablekb: 1, rel: 0, origin: location.origin },
        events: {
          onReady: () => { if (TEST) deck.player.mute(); resolve(deck); },
          onStateChange: ev => engine._onState(deck, ev.data),
          onError: ev => { log("error", { deck: elementId, code: ev.data, song: deck.song && deck.song.id }); engine._onError(deck, ev.data); },
        },
      });
    });
  }

  // Calcula como enlazar la cancion actual con la siguiente.
  function planTransition(cur, next) {
    const sc = cur.structure || {}, sn = next.structure || {};
    const curEnd = cur.duration;
    // La ultima frase cantada dura unos segundos despues de su marca de tiempo.
    const vocalsOut = sc.vocalEnd != null ? Math.min(sc.vocalEnd + 4, curEnd - 1) : curEnd - 8;
    const outroLeft = curEnd - vocalsOut;
    const nextIntro = sn.vocalStart != null ? sn.vocalStart : 8;
    // Duracion del solape: lo que permita el final de una y la intro de la otra (3..12 s).
    let overlap = Math.max(3, Math.min(12, outroLeft, Math.max(nextIntro, 3)));
    // Si la cancion actual tiene un final instrumental muy largo, salimos antes.
    const startAt = outroLeft > 20 ? vocalsOut + 2 : curEnd - overlap;
    const nextFrom = Math.max(0, nextIntro - overlap);
    return { startAt: +startAt.toFixed(2), overlap: +overlap.toFixed(2), nextFrom: +nextFrom.toFixed(2) };
  }

  const engine = {
    decks: [], active: 0, queue: [], index: -1,
    mix: true, shuffle: false, playing: false,
    transition: null, plan: null, onChange: () => {},
    events, log, planTransition,

    async init(songs) {
      await loadYouTubeApi();
      this.decks = [await makeDeck("deckA"), await makeDeck("deckB")];
      this.songs = songs;
      this.queue = songs.map((_, i) => i);
      setInterval(() => this._tick(), TICK_MS);
      log("ready", { test: TEST });
    },

    get deck() { return this.decks[this.active]; },
    get other() { return this.decks[1 - this.active]; },
    current() { return this.index >= 0 ? this.songs[this.queue[this.index]] : null; },
    nextSong() { return this.index + 1 < this.queue.length ? this.songs[this.queue[this.index + 1]] : null; },

    setShuffle(on) {
      this.shuffle = on;
      const cur = this.index >= 0 ? this.queue[this.index] : null;
      let rest = this.songs.map((_, i) => i).filter(i => i !== cur);
      if (on) for (let i = rest.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [rest[i], rest[j]] = [rest[j], rest[i]]; }
      this.queue = cur === null ? rest : [cur, ...rest];
      this.index = cur === null ? -1 : 0;
      this._prepareNext();
      log("shuffle", { on, queue: this.queue });
      this.onChange();
    },
    setMix(on) { this.mix = on; this._prepareNext(); log("mix", { on }); this.onChange(); },

    playIndex(queuePos, from = 0) {
      this._cancelTransition();
      this.other.player.stopVideo();
      this.index = queuePos;
      const song = this.current();
      this.deck.song = song;
      this._setVol(this.deck, 100);
      this.deck.player.loadVideoById({ videoId: song.source.videoId, startSeconds: from });
      this.playing = true;
      log("play", { song: song.id, from, deck: this.deck.id });
      this._prepareNext();
      this._updateMediaSession();
      this.onChange();
    },
    playSongId(id) {
      const qi = this.queue.findIndex(i => this.songs[i].id === id);
      this.playIndex(qi);
    },
    toggle() {
      if (this.index < 0) return this.playIndex(0);
      const decks = this.transition ? this.decks : [this.deck];
      if (this.playing) decks.forEach(d => d.player.pauseVideo()); else decks.forEach(d => d.player.playVideo());
      this.playing = !this.playing;
      log(this.playing ? "resume" : "pause", {});
      this._sendNowPlaying();
      this.onChange();
    },
    next() {
      if (this.index + 1 >= this.queue.length) return;
      this.playIndex(this.index + 1);
    },
    prev() {
      const pos = this.deck.player.getCurrentTime ? this.deck.player.getCurrentTime() : 0;
      if (pos > 3 || this.index === 0) return this.playIndex(this.index, 0);
      this.playIndex(this.index - 1);
    },
    position() { return this.deck.player.getCurrentTime ? this.deck.player.getCurrentTime() : 0; },

    // Deja la siguiente cancion cargada (en pausa) en el otro plato para que entre sin esperas.
    _prepareNext() {
      const cur = this.current(), nxt = this.nextSong();
      this.plan = cur && nxt && this.mix ? planTransition(cur, nxt) : null;
      if (!nxt || this.transition) return;
      this.other.song = nxt;
      this._setVol(this.other, 0);
      const from = this.plan ? this.plan.nextFrom : 0;
      this.other.player.cueVideoById({ videoId: nxt.source.videoId, startSeconds: from });
      log("cue", { song: nxt.id, from, plan: this.plan });
    },

    _tick() {
      if (!this.playing || this.index < 0) return;
      const pos = this.position();
      if (this.transition) return this._stepTransition();
      if (this.plan && pos >= this.plan.startAt) this._startTransition();
    },

    _startTransition() {
      const nxt = this.nextSong();
      if (!nxt) return;
      const t = { from: this.deck, to: this.other, start: performance.now(), dur: this.plan.overlap * 1000, plan: this.plan };
      this.transition = t;
      t.to.player.seekTo(this.plan.nextFrom, true);
      t.to.player.playVideo();
      log("mix-start", { from: t.from.song.id, to: nxt.id, atPos: +this.position().toFixed(2), plan: this.plan });
    },

    _stepTransition() {
      const t = this.transition;
      const k = Math.min(1, (performance.now() - t.start) / t.dur);
      // Fundido de potencia constante: el volumen total percibido se mantiene.
      this._setVol(t.from, Math.round(100 * Math.cos(k * Math.PI / 2)));
      this._setVol(t.to, Math.round(100 * Math.sin(k * Math.PI / 2)));
      if (k >= 1) this._finishTransition();
    },

    _finishTransition() {
      const t = this.transition;
      t.from.player.stopVideo();
      this.transition = null;
      this.active = 1 - this.active;
      this.index += 1;
      log("mix-end", { now: this.current().id, pos: +this.position().toFixed(2) });
      this._prepareNext();
      this._updateMediaSession();
      this.onChange();
    },

    _cancelTransition() {
      if (!this.transition) return;
      this.transition.to.player.stopVideo();
      this.transition = null;
    },

    _setVol(deck, v) {
      deck.volume = v;
      deck.player.setVolume(v);
      if (TEST) deck.player.mute();
    },

    _onState(deck, state) {
      log("state", { deck: deck.id, state, song: deck.song && deck.song.id });
      // Modo normal (o mezcla imposible): al terminar, la siguiente sin huecos.
      if (state === YT.PlayerState.ENDED && deck === this.deck && !this.transition && this.playing) {
        if (this.index + 1 < this.queue.length) {
          this.active = 1 - this.active;
          this.index += 1;
          this._setVol(this.deck, 100);
          this.deck.player.playVideo();
          log("gapless", { now: this.current().id });
          this._prepareNext();
          this._updateMediaSession();
          this.onChange();
        } else { this.playing = false; this.onChange(); }
      }
    },

    _onError(deck, code) {
      // Si un video no se puede reproducir, saltamos a la siguiente en vez de quedarnos parados.
      if (deck === this.deck && this.playing) this.next();
    },

    // Ordenes de la pantalla bloqueada / auriculares (llegan desde la app nativa).
    remote(cmd, arg) {
      log("remote", { cmd, arg });
      if (cmd === "play" && !this.playing) this.toggle();
      else if (cmd === "pause" && this.playing) this.toggle();
      else if (cmd === "toggle") this.toggle();
      else if (cmd === "next") this.next();
      else if (cmd === "prev") this.prev();
      else if (cmd === "seek" && typeof arg === "number") { this._cancelTransition(); this.deck.player.seekTo(arg, true); }
      this._sendNowPlaying();
    },

    // Avisos de la app nativa: segundo plano, primer plano, llamadas, etc.
    nativeLifecycle(evt, shouldResume) {
      log("lifecycle", { evt, playing: this.playing, state: this.deck.player.getPlayerState() });
      if ((evt === "background" || (evt === "interruption-ended" && shouldResume)) && this.playing) {
        // Si iOS ha pausado el video al bloquear, lo reanudamos.
        [300, 1000, 2500].forEach(ms => setTimeout(() => {
          const st = this.deck.player.getPlayerState();
          if (this.playing && st === YT.PlayerState.PAUSED) {
            log("auto-resume", { afterMs: ms });
            this.deck.player.playVideo();
            if (this.transition) this.transition.to.player.playVideo();
          }
        }, ms));
      }
    },

    _sendNowPlaying() {
      const s = this.current();
      if (!s || !NATIVE()) return;
      window.webkit.messageHandlers.native.postMessage({
        type: "nowPlaying", title: s.title, artist: [s.artist, ...(s.featuring || [])].join(", "),
        duration: s.duration, position: this.position(), playing: this.playing,
        artwork: s.cover || `https://i.ytimg.com/vi/${s.source.videoId}/hqdefault.jpg`,
      });
    },

    _updateMediaSession() {
      this._sendNowPlaying();
      const s = this.current();
      if (!s || !("mediaSession" in navigator)) return;
      navigator.mediaSession.metadata = new MediaMetadata({
        title: s.title, artist: [s.artist, ...(s.featuring || [])].join(", "),
        artwork: [{ src: s.cover || `https://i.ytimg.com/vi/${s.source.videoId}/hqdefault.jpg`, sizes: "480x360" }],
      });
      navigator.mediaSession.setActionHandler("play", () => this.toggle());
      navigator.mediaSession.setActionHandler("pause", () => this.toggle());
      navigator.mediaSession.setActionHandler("nexttrack", () => this.next());
      navigator.mediaSession.setActionHandler("previoustrack", () => this.prev());
    },
  };

  window.engine = engine;
})();
