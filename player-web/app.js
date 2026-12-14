// Interfaz de la prueba: lista de canciones, reproductor y botones.
(async function () {
  const $ = id => document.getElementById(id);
  // Dentro de la app del iPhone, la lista se descarga de GitHub para poder anadir canciones
  // sin reinstalar la app. Si no hay conexion, se usa la copia que va dentro de la app.
  const REMOTE_LIBRARY = "https://ibaiiibr.github.io/mi-musica/library.json";
  async function loadLibrary() {
    if (window.__NATIVE__) {
      try {
        const r = await fetch(REMOTE_LIBRARY, { cache: "no-store" });
        if (r.ok) return await r.json();
      } catch (_) { /* sin conexion: copia local */ }
    }
    return (await fetch("library.json")).json();
  }
  const songs = await loadLibrary();
  const cover = s => s.cover || `https://i.ytimg.com/vi/${s.source.videoId}/hqdefault.jpg`;
  const artists = s => [s.artist, ...(s.featuring || [])].join(", ");

  $("list").innerHTML = songs.map(s =>
    `<li data-id="${s.id}"><img src="${cover(s)}" alt=""><div><div>${s.title}</div><div class="a">${artists(s)}</div></div></li>`
  ).join("");
  $("list").addEventListener("click", e => {
    const li = e.target.closest("li");
    if (li) engine.playSongId(li.dataset.id);
  });

  function render() {
    const s = engine.current();
    $("btnPlay").textContent = engine.playing ? "⏸" : "▶";
    $("btnMix").setAttribute("aria-pressed", engine.mix);
    $("btnShuffle").setAttribute("aria-pressed", engine.shuffle);
    document.querySelectorAll("#list li").forEach(li => li.classList.toggle("playing", !!s && li.dataset.id === s.id));
    if (!s) return;
    $("cover").src = cover(s);
    $("nowTitle").textContent = s.title;
    $("nowArtist").textContent = artists(s);
  }
  engine.onChange = render;

  $("btnPlay").onclick = () => engine.toggle();
  $("btnNext").onclick = () => engine.next();
  $("btnPrev").onclick = () => engine.prev();
  $("btnMix").onclick = () => engine.setMix(!engine.mix);
  $("btnShuffle").onclick = () => engine.setShuffle(!engine.shuffle);

  setInterval(() => {
    const s = engine.current();
    if (!s) return;
    $("bar").style.width = (100 * engine.position() / s.duration) + "%";
    $("nowState").textContent = engine.transition ? "Mezclando con la siguiente…" : "";
  }, 250);

  await engine.init(songs);
  render();
})();
