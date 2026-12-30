// Punto de entrada: conecta la interfaz con la lógica del juego.
// Pantallas: inicio → modos → (por cantante / preparar equipos) → partida → fin.
import { CONFIG } from './config.js';
import { cargarBiblioteca, artistasDestacados, cancionesDeArtista } from './biblioteca/biblioteca.js';
import { buscar } from './busqueda/buscador.js';
import { normalizar } from './busqueda/normalizar.js';
import { MotorAudio } from './audio/motor-audio.js';
import { Efectos } from './audio/efectos.js';
import { Juego } from './juego/juego.js';
import { TIPOS_PISTA } from './juego/pistas.js';
import { PartidaEquipos } from './juego/equipos.js';
import { Reloj } from './juego/reloj.js';
import { hayEscucha, escuchar } from './voz/escucha.js';
import { obtenerLetras } from './voz/letras.js';
import { comparar, esAcierto, soloTitulo, decidir, MAX_ESCUCHAS } from './voz/comparador.js';
import { GENEROS } from './biblioteca/biblioteca.js';
import { ReproductorYouTube, buscarVideo, enlaceBusquedaYouTube, enlaceSpotify } from './fuentes/youtube.js';
import { Visualizador } from './interfaz/visualizador.js';
import { guardarPartida, leerPartida, borrarPartida } from './juego/guardado.js';
import { prepararMovil, pantallaCompleta, mantenerEncendida } from './interfaz/movil.js';

const $ = (id) => document.getElementById(id);
const el = {
  inicio: $('inicio'), modos: $('modos'), cantante: $('cantante'), equipos: $('equipos'), fin: $('fin'),
  btnJugar: $('btnJugar'), btnJugarTexto: $('btnJugarTexto'), btnContinuar: $('btnContinuar'), continuarTexto: $('continuarTexto'), portadaInfo: $('portadaInfo'), chipArtistas: $('chipArtistas'),
  // por cantante
  buscaArtista: $('buscaArtista'), cuentaArtistas: $('cuentaArtistas'), artistas: $('artistas'), viniloSigla: $('viniloSigla'),
  artistaNombre: $('artistaNombre'), artistaTotal: $('artistaTotal'), subCompeticion: $('subCompeticion'), btnCantanteJugar: $('btnCantanteJugar'),
  // preparar equipos
  btnEquiposVolver: $('btnEquiposVolver'), equiposTitulo: $('equiposTitulo'), equiposSubtitulo: $('equiposSubtitulo'),
  jugadores1: $('jugadores1'), jugadores2: $('jugadores2'), reglaTemas: $('reglaTemas'), btnEquiposEmpezar: $('btnEquiposEmpezar'),
  // partida
  app: $('app'), rondaEtq: $('rondaEtq'), rondaNum: $('rondaNum'), rondaTotal: $('rondaTotal'), infoVuelta: $('infoVuelta'),
  btnSonido: $('btnSonido'), btnTerminar: $('btnTerminar'),
  marcador: $('marcador'), marcadorEq: [$('marcador1'), $('marcador2')], jug: [$('jug1'), $('jug2')],
  puntosEq: [$('puntos1'), $('puntos2')], totalEq: [$('total1'), $('total2')],
  reglas: $('reglas'), avisoVoz: $('avisoVoz'), respuestaEtq: $('respuestaEtq'),
  canta: $('canta'), btnCantar: $('btnCantar'), btnCantarTexto: $('btnCantarTexto'), cantaEstado: $('cantaEstado'), cantaOido: $('cantaOido'),
  vistaTitulo: $('vistaTitulo'), cantaTitulo: $('cantaTitulo'), btnPistaArtista: $('btnPistaArtista'),
  reloj: $('reloj'), relojTexto: $('relojTexto'), relojEtq: $('relojEtq'), relojBarra: $('relojBarra'),
  turno: $('turno'), turnoBanner: $('turnoBanner'), turnoEtq: $('turnoEtq'), turnoTitulo: $('turnoTitulo'), turnoValor: $('turnoValor'),
  pistasPanel: $('pistasPanel'),
  escenario: $('escenario'), vistaJuego: $('vistaJuego'), vistaResultado: $('vistaResultado'),
  btnPlay: $('btnPlay'), estadoTexto: $('estadoTexto'), tiempoActual: $('tiempoActual'), tiempoTotal: $('tiempoTotal'), barra: $('barra'),
  btnRepetir: $('btnRepetir'), btnMas: $('btnMas'), btnMasTexto: $('btnMasTexto'),
  resultadoSello: $('resultadoSello'), resultadoDetalle: $('resultadoDetalle'), resPortada: $('resPortada'), resPortadaVacia: $('resPortadaVacia'),
  resTitulo: $('resTitulo'), resArtista: $('resArtista'), resMeta: $('resMeta'), lnkSpotify: $('lnkSpotify'), lnkYoutube: $('lnkYoutube'),
  btnPreview: $('btnPreview'), ytZona: $('ytZona'), completaAviso: $('completaAviso'),
  pistas: $('pistas'), respuesta: document.querySelector('.respuesta'), campo: $('campoBusqueda'), btnLimpiar: $('btnLimpiar'),
  sugerencias: $('sugerencias'), seleccion: $('seleccion'), btnEnviar: $('btnEnviar'), btnEnviarTexto: $('btnEnviarTexto'),
  feedback: $('feedback'), btnRevelar: $('btnRevelar'), btnRevelarTexto: $('btnRevelarTexto'),
  btnSiguiente: $('btnSiguiente'), btnSiguienteTexto: $('btnSiguienteTexto'),
  cargando: $('cargando'), cargandoTexto: $('cargandoTexto'), btnReintentar: $('btnReintentar'),
  aviso: $('aviso'), confeti: $('confeti'), buscador: $('buscador'),
  // fin
  finChip: $('finChip'), finTitulo: $('finTitulo'), finTexto: $('finTexto'), podio: $('podio'),
  finClasificacion: $('finClasificacion'), finAcciones: $('finAcciones'),
};

const fmt = (s) => s.toFixed(1).replace('.', ',');
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const sigla = (nombre) => {
  const partes = nombre.replace(/[^\p{L}\p{N}\s]/gu, ' ').split(/\s+/).filter(Boolean);
  return (partes.length > 1 ? partes[0][0] + partes[1][0] : nombre.slice(0, 2)).toUpperCase();
};

const motor = new MotorAudio();
const efectos = new Efectos(motor);
const youtube = new ReproductorYouTube(el.ytZona);
let canciones = [];
let destacados = [];
let ajustes = { youtubeApiKey: '' };
let juego = null;
let modo = null; // { tipo: 'clasico' | 'equipos', artista: { key, nombre, total } | null }
let equipos = null; // PartidaEquipos cuando se juega por equipos
let seleccionada = null;
let sugeridas = [];
let indiceActivo = -1;
let visual = null;
let avisoTimer = 0;
let tokenResultado = 0;

// Acceso de depuración desde la consola del navegador (no afecta al juego).
window.__adivina = { get juego() { return juego; }, get equipos() { return equipos; }, motor, get canciones() { return canciones; } };

// ---------------------------------------------------------------- pantallas
const PANTALLAS = ['inicio', 'modos', 'cantante', 'equipos', 'app', 'fin'];
function mostrarPantalla(nombre) {
  for (const p of PANTALLAS) el[p].hidden = p !== nombre;
  document.body.dataset.pantalla = nombre;
  window.scrollTo(0, 0);
  mantenerEncendida(nombre === 'app'); // que el móvil no se bloquee a mitad de partida
  if (nombre === 'inicio') pintarContinuar();
}
document.querySelectorAll('[data-ir]').forEach((b) => b.addEventListener('click', () => mostrarPantalla(b.dataset.ir)));

// ---------------------------------------------------------------- arranque
(async function arrancar() {
  try {
    canciones = await cargarBiblioteca();
    try { const r = await fetch('data/ajustes.json', { cache: 'no-store' }); if (r.ok) ajustes = { ...ajustes, ...(await r.json()) }; } catch { /* opcional */ }
    if (!canciones.length) throw new Error('La biblioteca está vacía');
    destacados = artistasDestacados(canciones, 10);
    el.btnJugar.disabled = false;
    el.btnJugarTexto.textContent = 'JUGAR';
    el.portadaInfo.textContent = `${canciones.length} canciones · reguetón · trap latino · trap español · drill español`;
    el.chipArtistas.textContent = `${destacados.length} artistas`;
    pintarContinuar();
  } catch (err) {
    el.btnJugarTexto.textContent = 'No se pudo cargar';
    el.portadaInfo.textContent = `${err.message}. ${CONFIG.usarIntermediario ? '¿Has abierto el juego con JUGAR.bat?' : 'Comprueba internet y recarga la página.'}`;
  }
})();

el.btnJugar.addEventListener('click', () => { motor.ensure(); pantallaCompleta(); mostrarPantalla('modos'); });
prepararMovil();

// ---------------------------------------------------------------- partida guardada
// Los móviles pueden recargar la página por su cuenta (falta de memoria, cambiar de app…): se guarda cada paso.
let porRestaurar = null;
const NOMBRE_CANTAR = { cantala: 'Cántala', titulo: 'Te toca cantar' };

function guardar() {
  if (!juego?.actual) return;
  guardarPartida({ modo, juego: juego.foto(), equipos: equipos ? { ...equipos } : null, restan: el.reloj.hidden ? null : reloj.restan });
}

function pintarContinuar() {
  const g = canciones.length ? leerPartida() : null;
  el.btnContinuar.hidden = !g;
  if (!g) return;
  const nombre = [NOMBRE_CANTAR[g.modo.cantar] || (g.equipos ? 'Por equipos' : 'Clásico'), g.modo.artista?.nombre].filter(Boolean).join(' · ');
  el.continuarTexto.textContent = g.equipos
    ? `${nombre} · tema ${g.equipos.tema} · ${g.equipos.puntos.join(' a ')}`
    : `${nombre} · ronda ${g.juego.ronda}`;
}

el.btnContinuar.addEventListener('click', () => {
  const g = leerPartida();
  if (!g) { pintarContinuar(); return; }
  motor.ensure();
  pantallaCompleta();
  const eq = g.equipos ? PartidaEquipos.desde(g.equipos) : null;
  if (eq?.resuelto && eq.ultimoTema) { // ya estaba terminada: directamente al podio
    modo = g.modo; equipos = eq; juego = null;
    mostrarFinEquipos();
    return;
  }
  // El tema a medias vuelve a empezar desde el mismo punto (mismo turno, segundos y pistas).
  if (eq && !g.juego.resuelta) { porRestaurar = { ...g.juego, fase: eq.fase, restan: g.restan }; eq.tema -= 1; }
  else if (!g.juego.resuelta) porRestaurar = g.juego;
  iniciarModo(g.modo, { equipos: eq, foto: g.juego });
});

// ---------------------------------------------------------------- menú de modos
document.querySelectorAll('[data-modo]').forEach((b) => b.addEventListener('click', () => {
  motor.ensure(); // el audio necesita un gesto del usuario
  const m = b.dataset.modo;
  if (m === 'clasico') iniciarModo({ tipo: 'clasico', artista: null });
  else if (m === 'equipos') abrirPrepararEquipos(null);
  else if (m === 'cantala' || m === 'titulo') abrirPrepararEquipos(null, m);
  else if (m === 'cantante') abrirCantante();
}));

// ---------------------------------------------------------------- por cantante
let artistaElegido = null;
let formaCantante = 'clasico';

function abrirCantante() {
  if (!artistaElegido) artistaElegido = destacados[0] || null;
  el.buscaArtista.value = '';
  pintarArtistas();
  pintarPanelArtista();
  elegirForma(formaCantante);
  mostrarPantalla('cantante');
}

function pintarArtistas() {
  const q = normalizar(el.buscaArtista.value.trim());
  const lista = q ? destacados.filter((a) => normalizar(a.nombre).includes(q)) : destacados;
  el.cuentaArtistas.textContent = `${destacados.length} artistas`;
  el.artistas.innerHTML = lista.length
    ? lista.map((a) => `<button class="artista" role="radio" aria-checked="${a.key === artistaElegido?.key}" data-key="${esc(a.key)}">
        <span class="artista__sigla">${esc(sigla(a.nombre))}</span>
        <span class="artista__nombre">${esc(a.nombre)}</span>
        <span class="artista__total">${a.total} temas</span>
      </button>`).join('')
    : '<p class="artistas__vacio">Ese artista no tiene 10 temas en la biblioteca.</p>';
}
el.buscaArtista.addEventListener('input', pintarArtistas);
el.buscaArtista.addEventListener('keydown', (e) => {
  if (e.key !== 'Enter') return;
  const primero = el.artistas.querySelector('.artista');
  if (primero) primero.click();
});
el.artistas.addEventListener('click', (e) => {
  const b = e.target.closest('.artista');
  if (!b) return;
  artistaElegido = destacados.find((a) => a.key === b.dataset.key);
  el.artistas.querySelectorAll('.artista').forEach((x) => x.setAttribute('aria-checked', String(x === b)));
  pintarPanelArtista();
});

function pintarPanelArtista() {
  const a = artistaElegido;
  el.viniloSigla.textContent = a ? sigla(a.nombre) : '';
  el.artistaNombre.textContent = a ? a.nombre : 'Elige un artista';
  el.artistaTotal.textContent = a ? `${a.total} temas para jugar` : '';
  el.btnCantanteJugar.disabled = !a;
  el.btnCantanteJugar.textContent = a ? `Jugar con ${a.nombre}` : 'Jugar';
}

function elegirForma(forma) {
  formaCantante = forma;
  document.querySelectorAll('[data-forma]').forEach((b) => b.setAttribute('aria-checked', String(b.dataset.forma === forma)));
  el.subCompeticion.hidden = forma !== 'competicion';
}
document.querySelectorAll('[data-forma]').forEach((b) => b.addEventListener('click', () => elegirForma(b.dataset.forma)));

el.btnCantanteJugar.addEventListener('click', () => {
  if (!artistaElegido) return;
  motor.ensure();
  if (formaCantante === 'clasico') iniciarModo({ tipo: 'clasico', artista: artistaElegido });
  else abrirPrepararEquipos(artistaElegido);
});

// ---------------------------------------------------------------- preparar equipos
let artistaEquipos = null;
let cantarEquipos = null; // null | 'cantala' | 'titulo'
const reglasEquipos = el.reglas.innerHTML;
function abrirPrepararEquipos(artista, cantar = null) {
  artistaEquipos = artista;
  cantarEquipos = cantar;
  const total = artista ? cancionesDeArtista(canciones, artista.key).length : canciones.length;
  const porEquipo = PartidaEquipos.temasPorEquipo(total);
  el.equiposTitulo.textContent = cantar ? NOMBRE_CANTAR[cantar] : artista ? `Por equipos · ${artista.nombre}` : 'Por equipos';
  el.equiposSubtitulo.textContent = artista
    ? `Solo sonarán temas donde aparece ${artista.nombre}.`
    : cantar === 'cantala' ? 'Suena un trozo y el equipo tiene que cantar la canción.'
      : cantar === 'titulo' ? 'Sale el título y el equipo tiene que cantar la canción.'
        : 'Dos equipos, una pantalla. Gana quien más puntos sume.';
  el.reglas.innerHTML = !cantar ? reglasEquipos : `
    <li><b>Por turnos:</b> equipo 1, equipo 2, equipo 1… <span id="reglaTemas"></span>.</li>
    <li><b>Cantad la letra</b> unos 10 segundos, la parte que queráis. No vale tararear ni decir solo el título.</li>
    <li><b>Un intento:</b> si el juego os oye mal, os pide otro trozo sin gastarlo. Mientras cantáis, el reloj se para.</li>
    <li><b>Puntos:</b> ${cantar === 'cantala' ? '3 con 1 segundo; cada ampliación de +2 s resta 1 (mínimo 1).' : '3 solo con el título; 2 si pedís ver el artista.'}</li>
    <li><b>Tiempo:</b> 2 minutos por tema. Si falláis, el otro equipo tiene un intento y 1 minuto para robar por 1 punto.</li>`;
  document.getElementById('reglaTemas').textContent = `${porEquipo} temas cada uno`;
  el.avisoVoz.hidden = !cantar;
  el.avisoVoz.textContent = hayEscucha
    ? 'El micrófono solo se enciende al pulsar Cantar. El navegador puede enviar la voz a Apple o Google para entenderla; el juego no la guarda. En iPhone, usad Safari y no el icono de inicio.'
    : 'Este navegador no entiende la voz. Usad Safari en el iPhone o Chrome en el ordenador.';
  el.btnEquiposEmpezar.disabled = !!cantar && !hayEscucha;
  el.btnEquiposVolver.onclick = () => (artista ? abrirCantante() : mostrarPantalla('modos'));
  mostrarPantalla('equipos');
  if (!matchMedia('(pointer: coarse)').matches) el.jugadores1.focus();
}
el.btnEquiposEmpezar.addEventListener('click', () => {
  motor.ensure();
  iniciarModo({
    tipo: 'equipos',
    artista: artistaEquipos,
    cantar: cantarEquipos,
    jugadores: [el.jugadores1.value.trim(), el.jugadores2.value.trim()],
  });
});

// ---------------------------------------------------------------- empezar una partida
async function iniciarModo(m, previo = {}) {
  motor.ensure();
  modo = m;
  const pool = m.artista ? cancionesDeArtista(canciones, m.artista.key) : canciones;
  equipos = m.tipo === 'equipos'
    ? (previo.equipos || new PartidaEquipos({ jugadores: m.jugadores, totalCanciones: pool.length }))
    : null;
  document.body.classList.toggle('modo-equipos', !!equipos);
  document.body.classList.toggle('modo-canta', !!m.cantar);
  document.body.classList.toggle('modo-titulo', m.cantar === 'titulo');
  el.canta.hidden = !m.cantar;
  el.vistaTitulo.hidden = m.cantar !== 'titulo';
  el.respuestaEtq.textContent = m.cantar ? 'AL MICRÓFONO' : '¿QUÉ CANCIÓN ES?';
  el.marcador.hidden = !equipos;
  el.turno.hidden = !equipos;
  el.pistasPanel.hidden = !!equipos;
  el.rondaEtq.textContent = equipos ? 'TEMA' : 'RONDA';
  el.rondaTotal.hidden = !equipos;
  el.infoVuelta.textContent = [NOMBRE_CANTAR[m.cantar] || (equipos ? 'Por equipos' : 'Clásico · sin puntos'), m.artista?.nombre].filter(Boolean).join(' · ');
  if (equipos) pintarMarcador();
  mostrarPantalla('app');
  if (!visual) visual = new Visualizador($('visual'), motor, { onNivel: (n) => document.body.style.setProperty('--nivel', n) });
  pararReloj();
  cancelarEscucha();
  juego?.cancelar();
  juego = new Juego({ canciones: pool, todas: canciones, motor, efectos, eventos, requisito: m.cantar ? letrasPreparadas : null });
  if (previo.foto) juego.restaurar(previo.foto); else porRestaurar = null;
  await juego.iniciar();
}

// ---------------------------------------------------------------- eventos del juego
let cargandoTimer = 0;
const eventos = {
  onCargando(si) {
    clearTimeout(cargandoTimer);
    if (si) {
      el.cargandoTexto.textContent = 'Preparando el siguiente tema…';
      el.btnReintentar.hidden = true;
      el.cargando.classList.remove('cargando--error');
      // Solo se muestra si tarda: con la precarga el cambio suele ser instantáneo y así no parpadea.
      cargandoTimer = setTimeout(() => { el.cargando.hidden = false; }, 250);
    } else el.cargando.hidden = true;
  },
  onError(msg) {
    clearTimeout(cargandoTimer);
    el.cargando.hidden = false;
    el.cargando.classList.add('cargando--error');
    el.cargandoTexto.textContent = msg;
    el.btnReintentar.hidden = false;
    el.btnReintentar.focus();
  },
  onAviso(msg) { mostrarAviso(msg, 5000); },
  onRonda(j) {
    if (equipos) equipos.nuevoTema();
    const r = porRestaurar;
    porRestaurar = null;
    const misma = r && r.cancion === j.actual.cancion.id;
    if (misma) j.extras = Math.min(r.extras, j.maxExtras);
    if (misma && equipos && r.fase === 'robo') equipos.pasarARobo();
    pintarRonda(j);
    if (misma && !equipos) {
      for (const b of [...el.pistas.children]) if (r.pistas.includes(b.dataset.id)) usarPista(TIPOS_PISTA.find((x) => x.id === b.dataset.id), b);
    }
    if (equipos) iniciarReloj(misma ? r.restan : null);
    guardar();
  },
  onProgreso(t, total) { pintarProgreso(t, total); },
  onFinFragmento() {
    el.btnPlay.classList.remove('sonando');
    if (equipos?.fase === 'robo') { el.estadoTexto.textContent = 'Podéis volver a escucharlo'; return; }
    el.estadoTexto.textContent = juego.extras < juego.maxExtras ? '¿Lo tenéis? Repetid o añadid 2 segundos' : '¿Lo tenéis? Ya no hay más segundos';
  },
  onAcierto(actual) {
    let premio = null;
    if (equipos) premio = equipos.acierto(juego.extras);
    mostrarResultado(actual, true, premio);
  },
  onFallo() {
    el.feedback.className = 'feedback';
    void el.feedback.offsetWidth; // reinicia la animación
    el.buscador.classList.remove('error'); void el.buscador.offsetWidth; el.buscador.classList.add('error');
    limpiarSeleccion(true);
    if (equipos) {
      if (equipos.fase === 'turno') { pasarARobo(`${equipos.nombre(equipos.turno)} ha fallado`); return; }
      equipos.nadie();
      juego.revelar();
      return;
    }
    el.feedback.textContent = 'No es esa. ¡Seguid intentándolo!';
    el.feedback.className = 'feedback feedback--error';
    el.campo.focus();
  },
  onRevelar(actual) {
    if (equipos && !equipos.resuelto) equipos.nadie();
    mostrarResultado(actual, false, null);
  },
};

// ---------------------------------------------------------------- ronda
function pintarRonda(j) {
  tokenResultado++;
  youtube.destruir();
  el.rondaNum.textContent = equipos ? equipos.tema : j.ronda;
  if (equipos) el.rondaTotal.textContent = `/ ${equipos.totalTemas}`;
  el.rondaNum.classList.remove('cambio'); void el.rondaNum.offsetWidth; el.rondaNum.classList.add('cambio');
  el.infoVuelta.title = `Vuelta ${j.vuelta} · ${j.selector.restantes.size} por sonar`;
  el.vistaResultado.hidden = true;
  el.vistaJuego.hidden = false;
  el.escenario.classList.remove('transicion', 'celebrar', 'rendirse'); void el.escenario.offsetWidth; el.escenario.classList.add('transicion');
  el.btnPlay.disabled = false;
  el.btnPlay.classList.remove('sonando');
  el.estadoTexto.textContent = 'Pulsa para escuchar';
  el.btnSiguiente.classList.remove('destacar');
  el.respuesta.classList.remove('bloqueada');
  el.campo.disabled = false;
  el.btnRevelar.disabled = false;
  el.feedback.textContent = '';
  el.feedback.className = 'feedback';
  limpiarSeleccion(true);
  if (modo.cantar) reiniciarCanto();
  pintarBarra(true);
  pintarProgreso(0, j.duracionFragmento);
  pintarPistas();
  if (equipos) { el.turno.hidden = false; el.turnoBanner.hidden = true; pintarMarcador(); pintarTurno(); }
  else { el.btnEnviarTexto.textContent = 'Enviar'; el.btnRevelarTexto.textContent = 'Revelar'; }
  el.btnSiguienteTexto.textContent = 'Siguiente canción';
  el.btnSiguiente.disabled = !!equipos; // por equipos, cada tema se resuelve antes de pasar
  actualizarBotonMas();
}

function pintarBarra(reset = false) {
  const max = juego.maxExtras;
  const total = 1 + max;
  if (reset || el.barra.children.length !== total) {
    el.barra.innerHTML = '';
    for (let i = 0; i < total; i++) {
      const seg = document.createElement('div');
      seg.className = 'barra__seg';
      seg.style.flexGrow = i === 0 ? CONFIG.fragmentSeconds : CONFIG.extraSeconds; // ancho proporcional a su duración
      seg.innerHTML = '<div class="barra__fill"></div>';
      el.barra.appendChild(seg);
    }
  }
  [...el.barra.children].forEach((seg, i) => {
    const abierto = i <= juego.extras;
    if (abierto && seg.classList.contains('bloqueado')) { seg.classList.add('nuevo'); }
    seg.classList.toggle('bloqueado', !abierto);
  });
}

function pintarProgreso(t, total) {
  el.tiempoActual.textContent = fmt(Math.min(t, total));
  el.tiempoTotal.textContent = fmt(total);
  const segDur = CONFIG.fragmentSeconds;
  [...el.barra.children].forEach((seg, i) => {
    const ini = i === 0 ? 0 : CONFIG.fragmentSeconds + (i - 1) * CONFIG.extraSeconds;
    const dur = i === 0 ? segDur : CONFIG.extraSeconds;
    const p = Math.max(0, Math.min(1, (t - ini) / dur));
    seg.firstChild.style.width = `${p * 100}%`;
  });
}

function actualizarBotonMas() {
  const quedan = juego.maxExtras - juego.extras;
  el.btnMas.disabled = quedan <= 0 || juego.resuelta || equipos?.fase === 'robo';
  el.btnMasTexto.textContent = quedan > 0 ? `+${CONFIG.extraSeconds} segundos · quedan ${quedan}` : 'Sin más segundos';
  if (equipos?.fase === 'turno') pintarTurno();
}

// ---------------------------------------------------------------- por equipos: marcador y turnos
function pintarMarcador() {
  for (const i of [0, 1]) {
    el.jug[i].textContent = equipos.jugadores[i] || '';
    el.puntosEq[i].innerHTML = equipos.resultados[i].map((r, k) => {
      const actual = !equipos.resuelto && equipos.turno === i && k === equipos.indiceTurno();
      return `<i class="${r || ''}${actual ? ' actual' : ''}"></i>`;
    }).join('');
    if (el.totalEq[i].textContent !== String(equipos.puntos[i])) {
      el.totalEq[i].textContent = equipos.puntos[i];
      el.totalEq[i].classList.remove('sube'); void el.totalEq[i].offsetWidth; el.totalEq[i].classList.add('sube');
    }
    el.marcadorEq[i].classList.toggle('activo', !equipos.resuelto && equipos.equipoQueJuega() === i);
  }
}

function pintarTurno() {
  const robo = equipos.fase === 'robo';
  const quien = equipos.equipoQueJuega();
  el.turno.style.setProperty('--turno', `var(--equipo${quien + 1})`);
  document.body.style.setProperty('--turno', `var(--equipo${quien + 1})`);
  el.turno.classList.toggle('robo', robo);
  document.body.classList.toggle('robo', robo);
  if (robo) {
    el.turnoEtq.textContent = 'OPORTUNIDAD DE ROBO';
    el.turnoTitulo.textContent = `${equipos.nombre(quien)}, un solo intento`;
    el.turnoValor.textContent = 'Robar vale 1 punto';
    el.btnEnviarTexto.textContent = 'Robar';
    el.btnRevelarTexto.textContent = 'No lo sabemos';
  } else {
    el.turnoBanner.hidden = true;
    el.turnoEtq.textContent = equipos.jugadores[quien] ? `TURNO · ${equipos.jugadores[quien].toUpperCase()}` : 'TURNO';
    el.turnoTitulo.textContent = `Le toca al ${equipos.nombre(quien)}`;
    const pts = equipos.valorActual(juego?.extras || 0);
    el.turnoValor.textContent = `Ahora vale ${pts} ${pts === 1 ? 'punto' : 'puntos'}`;
    el.btnEnviarTexto.textContent = 'Enviar';
    el.btnRevelarTexto.textContent = 'Pasar';
  }
}

// ---------------------------------------------------------------- por equipos: cuenta atrás
let ultimoSegundo = -1;
const reloj = new Reloj({
  onCambio(restan, total) {
    const s = Math.ceil(restan);
    el.relojBarra.style.transform = `scaleX(${restan / total})`;
    if (s === ultimoSegundo) return;
    ultimoSegundo = s;
    el.relojTexto.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
    el.reloj.classList.toggle('reloj--urgente', s <= 10);
    if (s % 5 === 0) guardar(); // para continuar con el tiempo que quedaba
  },
  onFin() {
    if (!equipos || !juego?.actual || juego.resuelta) return;
    efectos.error();
    limpiarSeleccion(true);
    if (equipos.fase === 'turno') pasarARobo(`Se acabó el tiempo del ${equipos.nombre(equipos.turno)}`);
    else { equipos.nadie(); juego.revelar(); }
  },
});
function iniciarReloj(restan) {
  const robo = equipos.fase === 'robo';
  const total = robo ? CONFIG.segundosRobo : CONFIG.segundosTurno;
  ultimoSegundo = -1;
  el.reloj.hidden = false;
  el.relojEtq.textContent = `${robo ? 'Robo' : 'Turno'} · ${equipos.nombre(equipos.equipoQueJuega())}`;
  reloj.iniciar(total, restan ?? total);
}
function pararReloj() { reloj.parar(); el.reloj.hidden = true; }

function pasarARobo(motivo) {
  const falla = equipos.turno;
  equipos.pasarARobo();
  if (modo.cantar) reiniciarCanto();
  iniciarReloj();
  guardar();
  el.turnoBanner.innerHTML = `<b>${esc(motivo)}</b>pierde el tema, pero no resta puntos`;
  el.turnoBanner.hidden = false;
  el.marcadorEq[falla].classList.remove('falla'); void el.marcadorEq[falla].offsetWidth; el.marcadorEq[falla].classList.add('falla');
  pintarMarcador();
  pintarTurno();
  actualizarBotonMas();
  el.estadoTexto.textContent = 'Robo: sin añadir segundos';
  el.feedback.textContent = '';
  el.campo.focus();
}

// ---------------------------------------------------------------- modos de cantar
let escucha = null; // sesión de micrófono en curso
let escuchas = []; // resultados del intento actual
let sordas = 0; // veces seguidas sin oír nada

/** Antes de que suene una canción hay que tener su letra; sin letra no se puede jugar y se descarta. */
async function letrasPreparadas(cancion) {
  const letras = await obtenerLetras(cancion);
  if (!letras.length) throw new Error('sin letra para comparar');
  return letras;
}

function reiniciarCanto() {
  cancelarEscucha();
  escuchas = [];
  sordas = 0;
  el.btnRevelar.disabled = false;
  el.btnCantar.disabled = false;
  el.btnCantarTexto.textContent = 'Cantar';
  el.cantaEstado.textContent = '';
  el.cantaOido.textContent = '';
  if (modo.cantar === 'titulo') {
    el.vistaTitulo.hidden = false;
    el.cantaTitulo.textContent = juego.actual.cancion.titulo;
    const visto = juego.extras > 0;
    el.btnPistaArtista.disabled = visto || equipos.fase === 'robo';
    el.btnPistaArtista.textContent = visto ? juego.actual.cancion.artistasTexto : 'Ver el artista · resta 1 punto';
  }
}

function cancelarEscucha() {
  const s = escucha;
  escucha = null;
  s?.parar();
  s?.limpiar();
}

el.btnPistaArtista.addEventListener('click', () => {
  if (!juego?.actual || juego.resuelta || equipos?.fase !== 'turno' || juego.extras) return;
  juego.extras = 1; // cuenta como una ampliación: vale 1 punto menos
  el.btnPistaArtista.disabled = true;
  el.btnPistaArtista.textContent = juego.actual.cancion.artistasTexto;
  pintarTurno();
  guardar();
});

el.btnCantar.addEventListener('click', async () => {
  if (escucha) { escucha.parar(); el.btnCantarTexto.textContent = 'Comprobando…'; el.btnCantar.disabled = true; return; }
  if (!juego?.actual || juego.resuelta) return;
  const { cancion, extra: letras } = juego.actual;
  juego.detenerAudio(); // que el micrófono no oiga la canción
  el.btnPlay.classList.remove('sonando');
  reloj.pausar();
  el.btnRevelar.disabled = true;
  el.canta.classList.add('oyendo');
  el.cantaEstado.textContent = 'Os escucho…';
  el.cantaOido.textContent = '';
  const hasta = Date.now() + CONFIG.segundosCanto * 1000;
  const pinta = () => {
    const s = Math.ceil((hasta - Date.now()) / 1000);
    if (s > 0 && !el.btnCantar.disabled) el.btnCantarTexto.textContent = `Ya está · ${s} s`;
    else if (s <= 0) el.btnCantarTexto.textContent = 'Comprobando…';
  };
  const tic = setInterval(pinta, 250);
  const sesion = escuchar({ segundos: CONFIG.segundosCanto, onTexto: (t) => { if (escucha === sesion) el.cantaOido.textContent = `«${t}»`; } });
  sesion.limpiar = () => { clearInterval(tic); el.canta.classList.remove('oyendo'); };
  escucha = sesion;
  pinta();
  let textos = [], fallo = null;
  try { textos = await sesion.fin; } catch (e) { fallo = e.message; }
  if (escucha !== sesion) return; // se cambió de tema o se terminó la partida
  escucha = null;
  sesion.limpiar();
  el.btnCantar.disabled = false;
  el.btnRevelar.disabled = false;

  const r = textos.flatMap((t) => letras.map((l) => comparar(t, l, cancion.titulo)))
    .sort((a, b) => esAcierto(b) - esAcierto(a) || b.puntos - a.puntos)[0];
  if (fallo || !r || r.oidas < 3) { // no se ha oído nada: nunca cuenta como fallo
    sordas += 1;
    el.btnCantarTexto.textContent = 'Cantar';
    el.cantaEstado.textContent = fallo || (sordas > 1
      ? 'Sigo sin oíros. Revisad el permiso del micrófono; en iPhone, abrid el juego en Safari'
      : 'No os he oído. Probad otra vez, más cerca del micrófono');
    reloj.reanudar();
    return;
  }
  sordas = 0;
  escuchas.push(r);
  const que = decidir(escuchas);
  if (que === 'acierto') { juego.responder(cancion.id); return; }
  if (que === 'no') { efectos.error(); eventos.onFallo(); return; }
  el.cantaEstado.textContent = soloTitulo(r) ? 'Eso es casi solo el título: cantad otra parte'
    : r.oidas < 8 ? 'Os he oído poco: cantad otro trozo' : 'Casi: cantad otro trozo para confirmarlo';
  el.btnCantarTexto.textContent = `Cantar otro trozo (${escuchas.length + 1} de ${MAX_ESCUCHAS})`;
  reloj.reanudar();
});

// ---------------------------------------------------------------- reproducción
function reproducir() {
  if (!juego?.actual || juego.resuelta || escucha || modo.cantar === 'titulo') return;
  juego.reproducirFragmento();
  el.btnPlay.classList.add('sonando');
  el.estadoTexto.textContent = 'Sonando…';
}
el.btnPlay.addEventListener('click', () => {
  if (!juego?.actual || juego.resuelta) return;
  if (motor.isPlaying) {
    juego.detenerAudio();
    el.btnPlay.classList.remove('sonando');
    pintarProgreso(0, juego.duracionFragmento);
    el.estadoTexto.textContent = 'Pulsa para escuchar';
  } else reproducir();
});
el.btnRepetir.addEventListener('click', reproducir);
el.btnMas.addEventListener('click', ampliar);
function ampliar() {
  if (!juego?.actual || juego.resuelta || equipos?.fase === 'robo' || escucha || modo.cantar === 'titulo') return;
  if (juego.ampliar()) {
    pintarBarra();
    actualizarBotonMas();
    guardar();
    el.btnPlay.classList.add('sonando');
    el.estadoTexto.textContent = `Sonando ${fmt(juego.duracionFragmento)} s…`;
  }
}

// ---------------------------------------------------------------- pistas
function pintarPistas() {
  el.pistas.innerHTML = '';
  for (const p of TIPOS_PISTA) {
    const b = document.createElement('button');
    b.className = `pista pista--${p.id}`;
    b.dataset.id = p.id;
    b.innerHTML = `<span class="pista__etq"><svg class="ico"><use href="#i-${p.icono}"/></svg>${p.etiqueta}</span><span class="pista__pulsa">Destapar</span>`;
    b.addEventListener('click', () => usarPista(p, b));
    el.pistas.appendChild(b);
  }
}
function usarPista(p, boton) {
  if (!juego?.actual || boton.classList.contains('usada')) return;
  const valor = juego.usarPista(p.id);
  revelarPista(p, boton, valor);
  guardar();
}
function revelarPista(p, boton, valor) {
  boton.classList.add('usada');
  boton.disabled = true;
  const etq = `<span class="pista__etq"><svg class="ico"><use href="#i-${p.icono}"/></svg>${p.etiqueta}</span>`;
  if (p.id === 'portada') {
    boton.innerHTML = valor
      ? `<img class="pista__img" src="${esc(valor)}" alt="Portada del álbum"><span>${etq}</span>`
      : `${etq}<span class="pista__valor">No disponible</span>`;
  } else {
    const grande = p.id === 'letra' || p.id === 'anio';
    boton.innerHTML = `${etq}<span class="pista__valor${grande ? ' pista__valor--grande' : ''}">${esc(valor)}</span>`;
  }
}
function revelarTodasLasPistas() {
  [...el.pistas.children].forEach((b) => {
    if (b.classList.contains('usada')) return;
    const p = TIPOS_PISTA.find((x) => x.id === b.dataset.id);
    const valor = juego.pistas.valor(p.id, juego.actual.cancion, juego.actual.info);
    revelarPista(p, b, valor);
    b.style.opacity = '.6';
  });
}

// ---------------------------------------------------------------- buscador
el.campo.addEventListener('input', () => {
  if (seleccionada && el.campo.value !== seleccionada.titulo) limpiarSeleccion(false);
  el.btnLimpiar.hidden = !el.campo.value;
  actualizarSugerencias();
});
el.campo.addEventListener('focus', () => { if (el.campo.value && !seleccionada) actualizarSugerencias(); });
el.campo.addEventListener('keydown', (e) => {
  if (e.key === 'ArrowDown') { e.preventDefault(); moverActiva(1); }
  else if (e.key === 'ArrowUp') { e.preventDefault(); moverActiva(-1); }
  else if (e.key === 'Escape') { cerrarSugerencias(); }
  else if (e.key === 'Enter') {
    e.preventDefault();
    if (!el.sugerencias.hidden && sugeridas.length) elegir(sugeridas[Math.max(0, indiceActivo)]);
    else if (seleccionada) enviar();
  }
});
el.btnLimpiar.addEventListener('click', () => { limpiarSeleccion(true); el.campo.focus(); });
document.addEventListener('click', (e) => { if (!e.target.closest('#buscador')) cerrarSugerencias(); });

function resaltar(texto, consulta) {
  const tokens = normalizar(consulta).split(' ').filter(Boolean);
  if (!tokens.length) return esc(texto);
  const base = normalizar(texto);
  // Solo resaltamos si el texto normalizado tiene la misma longitud (sin cambios de caracteres)
  if (base.length !== texto.length) return esc(texto);
  const marcas = new Array(texto.length).fill(false);
  for (const t of tokens) { let i = base.indexOf(t); while (i >= 0) { for (let k = i; k < i + t.length; k++) marcas[k] = true; i = base.indexOf(t, i + 1); } }
  let out = '', abierto = false;
  for (let i = 0; i < texto.length; i++) {
    if (marcas[i] && !abierto) { out += '<mark>'; abierto = true; }
    if (!marcas[i] && abierto) { out += '</mark>'; abierto = false; }
    out += esc(texto[i]);
  }
  return out + (abierto ? '</mark>' : '');
}

function actualizarSugerencias() {
  const q = el.campo.value.trim();
  if (!q) { cerrarSugerencias(); return; }
  sugeridas = buscar(canciones, q);
  indiceActivo = sugeridas.length ? 0 : -1;
  el.sugerencias.innerHTML = sugeridas.length
    ? `<li class="sug__cuenta" role="presentation">${sugeridas.length} ${sugeridas.length === 1 ? 'canción' : 'canciones'}</li>` + sugeridas.map((c, i) => `<li class="sug${i === 0 ? ' activa' : ''}" role="option" data-i="${i}">
        <span class="sug__num"><svg class="ico"><use href="#i-wave"/></svg></span>
        <span class="sug__txt"><div class="sug__titulo">${resaltar(c.titulo, q)}</div><div class="sug__artista">${resaltar(c.artistasTexto, q)}</div></span>
      </li>`).join('')
    : '<li class="sug sug--vacia">No hay canciones con ese nombre en la biblioteca</li>';
  el.sugerencias.hidden = false;
  el.sugerencias.scrollTop = 0;
}
el.sugerencias.addEventListener('mousedown', (e) => {
  const li = e.target.closest('.sug[data-i]');
  if (!li) return;
  e.preventDefault();
  elegir(sugeridas[Number(li.dataset.i)]);
});
function moverActiva(d) {
  if (el.sugerencias.hidden || !sugeridas.length) return;
  indiceActivo = (indiceActivo + d + sugeridas.length) % sugeridas.length;
  const filas = [...el.sugerencias.querySelectorAll('[data-i]')];
  filas.forEach((li, i) => li.classList.toggle('activa', i === indiceActivo));
  filas[indiceActivo]?.scrollIntoView({ block: 'nearest' });
}
function cerrarSugerencias() { el.sugerencias.hidden = true; }
function elegir(c) {
  if (!c) return;
  seleccionada = c;
  el.campo.value = c.titulo;
  el.btnLimpiar.hidden = false;
  cerrarSugerencias();
  el.seleccion.innerHTML = `<svg class="ico"><use href="#i-check"/></svg><div><b>${esc(c.titulo)}</b><span>${esc(c.artistasTexto)}</span></div>`;
  el.seleccion.hidden = false;
  el.btnEnviar.disabled = false;
  el.feedback.textContent = '';
  el.feedback.className = 'feedback';
  if (matchMedia('(pointer: coarse)').matches) el.campo.blur(); // cierra el teclado del móvil
  el.btnEnviar.focus();
}
function limpiarSeleccion(borrarTexto) {
  seleccionada = null;
  el.seleccion.hidden = true;
  el.btnEnviar.disabled = true;
  if (borrarTexto) { el.campo.value = ''; el.btnLimpiar.hidden = true; cerrarSugerencias(); }
}
el.btnEnviar.addEventListener('click', enviar);
function enviar() {
  if (!seleccionada || !juego?.actual || juego.resuelta) return;
  juego.responder(seleccionada.id);
}

// Revelar (Clásico) · Pasar / No lo sabemos (Por equipos)
el.btnRevelar.addEventListener('click', () => {
  if (!juego?.actual || juego.resuelta) return;
  if (equipos?.fase === 'turno') { limpiarSeleccion(true); pasarARobo(`${equipos.nombre(equipos.turno)} pasa`); return; }
  juego.revelar();
});

// ---------------------------------------------------------------- resultado y canción completa
function mostrarResultado(actual, acierto, premio) {
  const { cancion, info } = actual;
  const token = ++tokenResultado;
  pararReloj();
  cancelarEscucha();
  el.vistaTitulo.hidden = true;
  el.btnCantar.disabled = true;
  guardar();
  el.btnPlay.classList.remove('sonando');
  document.body.classList.remove('robo');
  el.vistaJuego.hidden = true;
  el.vistaResultado.hidden = false;
  el.resultadoSello.className = `sello ${acierto ? 'sello--acierto' : 'sello--revelada'}`;
  el.resultadoSello.textContent = acierto ? (premio?.robado ? 'ROBADA' : 'ACIERTO') : 'LA RESPUESTA ERA…';
  el.resultadoDetalle.hidden = !equipos;
  if (equipos) {
    if (premio) {
      const seg = juego.duracionFragmento;
      const como = premio.robado ? 'roba el tema' : modo.cantar === 'titulo' ? 'la ha cantado' : `la ha sacado con ${fmt(seg).replace(',0', '')} ${seg === 1 ? 'segundo' : 'segundos'}`;
      el.resultadoDetalle.innerHTML = `<span class="equipo-pill" style="--c:var(--equipo${premio.equipo + 1})">${esc(equipos.nombre(premio.equipo).toUpperCase())}</span>
        <span>${como}</span><span class="mas-puntos">+${premio.puntos}</span>`;
    } else el.resultadoDetalle.innerHTML = '<span>Nadie suma en este tema.</span>';
    pintarMarcador();
    el.turno.hidden = true;
  }
  el.resTitulo.textContent = cancion.titulo;
  el.resArtista.textContent = cancion.artistasTexto;
  el.resMeta.textContent = [info.album || cancion.album, cancion.anio, GENEROS[cancion.genero]].filter(Boolean).join(' · ');
  if (info.portada) { el.resPortada.src = info.portada; el.resPortada.alt = `Portada de ${info.album || cancion.album}`; el.resPortada.hidden = false; el.resPortadaVacia.hidden = true; }
  else { el.resPortada.hidden = true; el.resPortadaVacia.hidden = false; }
  el.lnkSpotify.href = enlaceSpotify(cancion);
  el.lnkYoutube.href = enlaceBusquedaYouTube(cancion);
  el.respuesta.classList.add('bloqueada');
  el.campo.disabled = true;
  el.btnEnviar.disabled = true;
  el.btnRevelar.disabled = true;
  el.btnMas.disabled = true;
  cerrarSugerencias();
  el.feedback.textContent = acierto ? '¡Temazo acertado!' : '';
  el.feedback.className = acierto ? 'feedback feedback--ok' : 'feedback';
  el.btnSiguiente.classList.add('destacar');
  el.btnSiguiente.disabled = false;
  if (equipos?.ultimoTema) el.btnSiguienteTexto.textContent = 'Ver resultados';
  revelarTodasLasPistas();
  el.escenario.classList.remove('celebrar', 'rendirse'); void el.escenario.offsetWidth;
  el.escenario.classList.add(acierto ? 'celebrar' : 'rendirse');
  if (acierto) lanzarConfeti();
  reproducirCompleta(cancion, token);
}

async function reproducirCompleta(cancion, token) {
  el.ytZona.hidden = true;
  el.completaAviso.hidden = true;
  youtube.destruir();
  let videoId = cancion.completa?.youtubeId || null;
  if (!videoId && ajustes.youtubeApiKey) {
    try { videoId = await buscarVideo(cancion, ajustes.youtubeApiKey); } catch (e) { console.warn('[youtube] búsqueda fallida', e); }
  }
  if (token !== tokenResultado) return; // ya se cambió de ronda
  if (videoId) {
    el.ytZona.hidden = false;
    let fallo = false;
    try {
      await youtube.reproducir(videoId, {
        onError: () => { fallo = true; },
        onPlaying: () => juego?.detenerAudio(), // nunca dos audios a la vez
      });
    } catch { fallo = true; }
    if (token !== tokenResultado) { youtube.destruir(); return; }
    if (!fallo) return;
    youtube.destruir();
    el.ytZona.hidden = true;
  }
  reproducirPreviewTrasResultado(videoId ? 'YouTube no permite reproducir este vídeo aquí.' : null);
}

function reproducirPreviewTrasResultado(motivo) {
  el.completaAviso.hidden = false;
  el.completaAviso.innerHTML = `${motivo ? esc(motivo) + ' ' : ''}Sonando la <b>preview oficial de 30 s</b>. Para escucharla entera, ábrela en Spotify o búscala en YouTube.
    <div class="completa__progreso"><i id="previewBarra"></i></div>`;
  const barra = document.getElementById('previewBarra');
  juego.reproducirPreviewCompleta({ onProgress: (t, total) => { if (barra) barra.style.width = `${(t / total) * 100}%`; } });
}
el.btnPreview.addEventListener('click', () => {
  youtube.detener();
  reproducirPreviewTrasResultado(null);
});

// ---------------------------------------------------------------- siguiente / terminar
async function pasarCancion() {
  if (!juego) return;
  if (equipos?.ultimoTema && equipos.resuelto) { mostrarFinEquipos(); return; }
  const actual = juego;
  el.btnSiguiente.disabled = true;
  tokenResultado++;
  youtube.destruir();
  try { await actual.siguiente(); }
  finally { el.btnSiguiente.disabled = !!equipos && !equipos.resuelto; }
}
el.btnSiguiente.addEventListener('click', pasarCancion);
el.btnReintentar.addEventListener('click', pasarCancion);

function pararTodo({ cancelar }) {
  pararReloj();
  cancelarEscucha();
  tokenResultado++;
  clearTimeout(cargandoTimer);
  el.cargando.hidden = true;
  youtube.destruir();
  document.body.classList.remove('robo');
  if (cancelar) juego?.cancelar(); else juego?.detenerAudio();
}

el.btnTerminar.addEventListener('click', () => {
  if (!juego) return;
  if (equipos) { mostrarFinEquipos({ terminada: true }); return; }
  const n = juego.ronda;
  borrarPartida();
  pararTodo({ cancelar: true });
  juego = null;
  el.finChip.textContent = modo.artista ? `Clásico · ${modo.artista.nombre}` : 'Clásico';
  el.finTitulo.innerHTML = 'GRACIAS<br>POR JUGAR';
  el.finTexto.textContent = `Habéis jugado ${n} ${n === 1 ? 'ronda' : 'rondas'}. ¿Otra?`;
  el.podio.hidden = true;
  el.finClasificacion.hidden = true;
  el.finAcciones.innerHTML = `<p class="revancha__titulo">¿Otra ronda?</p>
    <button class="revancha__op revancha__op--neon" data-fin="otra"><b>Nueva partida</b><span>Mismo modo, temas nuevos</span></button>
    <button class="enlace" data-fin="modos">Volver a los modos</button>`;
  mostrarPantalla('fin');
});

function mostrarFinEquipos({ terminada = false } = {}) {
  pararTodo({ cancelar: terminada });
  if (terminada) { juego = null; borrarPartida(); }
  const e = equipos;
  const ganador = e.puntos[0] === e.puntos[1] ? -1 : (e.puntos[0] > e.puntos[1] ? 0 : 1);
  el.finChip.textContent = terminada ? `Tema ${e.tema} / ${e.totalTemas} · partida terminada` : `${e.totalTemas} / ${e.totalTemas} · fin de la partida`;
  el.finTitulo.textContent = ganador < 0 ? 'EMPATE' : 'CAMPEÓN';
  el.finTexto.textContent = ganador < 0
    ? `Los dos equipos con ${e.puntos[0]} puntos. Toca desempatar.`
    : `${e.nombre(ganador)} gana ${e.puntos[ganador]} a ${e.puntos[1 - ganador]}.`;
  // El ganador en el centro y más alto (en empate, los dos a la misma altura).
  const orden = ganador === 1 ? [0, 1] : [1, 0];
  const maxPts = Math.max(1, ...e.puntos);
  el.podio.innerHTML = orden.map((i) => {
    const gana = ganador < 0 || i === ganador;
    const alto = Math.round(130 + 120 * (e.puntos[i] / maxPts));
    return `<div class="podio__col podio__col--${i + 1}${gana ? ' gana' : ''}">
      ${gana ? '<svg class="podio__corona"><use href="#i-crown"/></svg>' : ''}
      <span class="podio__avatar">${i + 1}</span>
      <p class="podio__nombre">${esc(e.nombre(i))}</p>
      <p class="podio__jug">${esc(e.jugadores[i] || '')}</p>
      <div class="podio__bloque" style="height:${alto}px;animation-delay:${gana ? 0 : .3}s">
        <span class="podio__pos">${gana ? 1 : 2}</span><span class="podio__pts">${e.puntos[i]} pts</span>
      </div></div>`;
  }).join('');
  el.podio.hidden = false;
  const filas = [0, 1].sort((a, b) => e.puntos[b] - e.puntos[a]);
  el.finClasificacion.innerHTML = '<p class="etiqueta">CLASIFICACIÓN</p>' + filas.map((i, k) => `
    <div class="clasif__fila"><span class="clasif__pos">${ganador < 0 ? 1 : k + 1}</span>
      <span class="clasif__nombre">${esc(e.nombre(i))}<span>${e.aciertos[i]} ${e.aciertos[i] === 1 ? "acierto" : "aciertos"} · ${e.robos[i]} ${e.robos[i] === 1 ? "robo" : "robos"}</span></span>
      <span class="clasif__pts">${e.puntos[i]}</span></div>`).join('');
  el.finClasificacion.hidden = false;
  el.finAcciones.innerHTML = `<p class="revancha__titulo">¿Revancha?</p>
    <button class="revancha__op revancha__op--neon" data-fin="seguir"><b>Seguir sumando</b><span>Los puntos se acumulan toda la noche</span></button>
    <button class="revancha__op revancha__op--cian" data-fin="cero"><b>Empezar de 0</b><span>Los dos equipos vuelven a cero</span></button>
    <button class="enlace" data-fin="modos">Volver a los modos</button>`;
  mostrarPantalla('fin');
  efectos.acierto();
  lanzarConfeti();
}

el.finAcciones.addEventListener('click', async (e) => {
  const b = e.target.closest('[data-fin]');
  if (!b) return;
  const accion = b.dataset.fin;
  if (accion === 'modos') { borrarPartida(); pararTodo({ cancelar: true }); juego = null; mostrarPantalla('modos'); return; }
  if (accion === 'otra') { iniciarModo(modo); return; }
  // Revancha por equipos: misma partida de canciones (no se repiten) salvo que se terminara a mitad.
  equipos.revancha({ mantenerPuntos: accion === 'seguir' });
  pintarMarcador();
  if (!juego) { await iniciarModo(modo, { equipos }); return; }
  mostrarPantalla('app');
  tokenResultado++;
  await juego.siguiente();
});

// ---------------------------------------------------------------- sonidos y teclado
el.btnSonido.addEventListener('click', () => {
  efectos.enabled = !efectos.enabled;
  el.btnSonido.innerHTML = `<svg class="ico"><use href="#i-${efectos.enabled ? 'sound' : 'mute'}"/></svg>`;
});
document.addEventListener('keydown', (e) => {
  if (el.app.hidden || !juego) return;
  const escribiendo = e.target === el.campo;
  if (e.code === 'Space' && !escribiendo && e.target.tagName !== 'BUTTON') { e.preventDefault(); el.btnPlay.click(); }
  else if ((e.key === '+' || e.code === 'NumpadAdd') && !escribiendo) { e.preventDefault(); ampliar(); }
});

// ---------------------------------------------------------------- avisos y confeti
function mostrarAviso(msg, ms = 4000) {
  el.aviso.textContent = msg;
  el.aviso.hidden = false;
  clearTimeout(avisoTimer);
  avisoTimer = setTimeout(() => { el.aviso.hidden = true; }, ms);
}
function lanzarConfeti() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const colores = ['#ff2bd6', '#18f0ff', '#ffd000', '#3dff9a', '#a46bff'];
  const frag = document.createDocumentFragment();
  for (let i = 0; i < 70; i++) {
    const p = document.createElement('i');
    const color = colores[i % colores.length];
    p.style.left = `${Math.random() * 100}vw`;
    p.style.background = color;
    p.style.boxShadow = `0 0 10px ${color}`;
    if (i % 3 === 0) { p.style.borderRadius = '50%'; p.style.height = p.style.width; }
    p.style.setProperty('--dx', `${(Math.random() - 0.5) * 240}px`);
    p.style.setProperty('--rot', `${Math.random() * 720 - 360}deg`);
    p.style.animationDuration = `${1.8 + Math.random() * 1.6}s`;
    p.style.animationDelay = `${Math.random() * 0.25}s`;
    p.style.width = `${6 + Math.random() * 6}px`;
    frag.appendChild(p);
  }
  el.confeti.appendChild(frag);
  setTimeout(() => { el.confeti.innerHTML = ''; }, 3800);
}
