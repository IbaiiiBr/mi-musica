// Selección aleatoria con criterio.
// Reglas:
//  - No repite canciones dentro de una vuelta (hasta agotar la biblioteca).
//  - Evita que dos canciones seguidas compartan artista (incluidas colaboraciones).
//  - Evita tres canciones seguidas de la misma época o del mismo género.
//  - Evita encadenar demasiadas del mismo origen (España / Latinoamérica).
//  - Si las reglas no se pueden cumplir (al final de una vuelta), se relajan en orden.
// Al agotarse la biblioteca empieza una nueva vuelta aleatoria y se avisa.

function comparteArtista(a, b) {
  if (!a || !b) return false;
  return a._artistaKeys.some((k) => b._artistaKeys.includes(k));
}

export class Selector {
  constructor(canciones, random = Math.random) {
    this.todas = canciones;
    this.random = random;
    this.vuelta = 1;
    this.restantes = new Set(canciones.map((c) => c.id));
    this.historial = []; // canciones ya sonadas (orden)
    this.descartadas = new Set(); // sin audio disponible en esta sesión
  }

  /** Estado mínimo para poder continuar la partida tras recargar la página. */
  foto() {
    return {
      vuelta: this.vuelta,
      restantes: [...this.restantes],
      historial: this.historial.slice(-3).map((c) => c.id),
      descartadas: [...this.descartadas],
    };
  }
  restaurar(f) {
    const porId = new Map(this.todas.map((c) => [c.id, c]));
    this.vuelta = f.vuelta;
    this.restantes = new Set(f.restantes.filter((id) => porId.has(id)));
    this.historial = f.historial.map((id) => porId.get(id)).filter(Boolean);
    this.descartadas = new Set(f.descartadas);
  }

  get totalDisponibles() { return this.todas.length - this.descartadas.size; }

  marcarNoDisponible(cancion) {
    this.descartadas.add(cancion.id);
    this.restantes.delete(cancion.id);
    const i = this.historial.lastIndexOf(cancion);
    if (i >= 0) this.historial.splice(i, 1);
  }

  _ultimas(n) { return this.historial.slice(-n); }

  /** Devuelve { cancion, nuevaVuelta } */
  siguiente() {
    let nuevaVuelta = false;
    let pool = this.todas.filter((c) => this.restantes.has(c.id) && !this.descartadas.has(c.id));
    if (!pool.length) {
      if (this.totalDisponibles === 0) return { cancion: null, nuevaVuelta: false };
      this.vuelta += 1;
      nuevaVuelta = true;
      this.restantes = new Set(this.todas.filter((c) => !this.descartadas.has(c.id)).map((c) => c.id));
      pool = this.todas.filter((c) => this.restantes.has(c.id));
    }

    const p1 = this._ultimas(1)[0];
    const ult2 = this._ultimas(2);
    const ult3 = this._ultimas(3);
    const mismo = (lista, key) => lista.length >= 2 && lista.every((c) => c[key] === lista[0][key]);

    const reglas = [
      // 1. no compartir artista con las 3 últimas
      (c) => !ult3.some((u) => comparteArtista(u, c)),
      // 2. no 3 seguidas misma época
      (c) => !(mismo(ult2, 'epoca') && ult2[0].epoca === c.epoca),
      // 3. no 3 seguidas mismo género
      (c) => !(mismo(ult2, 'genero') && ult2[0].genero === c.genero),
      // 4. no 4 seguidas mismo origen
      (c) => !(ult3.length === 3 && ult3.every((u) => u.origen === c.origen)),
      // 5. evitar la misma época que la anterior si hay alternativas (más variedad)
      (c) => !p1 || c.epoca !== p1.epoca || this.random() < 0.35,
    ];

    let candidatos = pool;
    for (let n = reglas.length; n >= 0; n--) {
      const activas = reglas.slice(0, n);
      const filtrados = pool.filter((c) => activas.every((r) => r(c)));
      if (filtrados.length) { candidatos = filtrados; break; }
    }
    // Al empezar una vuelta nueva, nunca repetir justo la última que sonó.
    if (p1 && candidatos.length > 1) candidatos = candidatos.filter((c) => c.id !== p1.id);

    // Sorteo ponderado: los artistas con más canciones pendientes salen antes,
    // así no se acumulan al final de la vuelta (lo que obligaría a repetir artista seguido).
    const pendientes = new Map();
    for (const c of pool) for (const k of c._artistaKeys) pendientes.set(k, (pendientes.get(k) || 0) + 1);
    const pesos = candidatos.map((c) => Math.max(...c._artistaKeys.map((k) => pendientes.get(k) || 1)));
    const suma = pesos.reduce((a, b) => a + b, 0);
    let r = this.random() * suma;
    let cancion = candidatos[candidatos.length - 1];
    for (let i = 0; i < candidatos.length; i++) { r -= pesos[i]; if (r <= 0) { cancion = candidatos[i]; break; } }
    this.restantes.delete(cancion.id);
    this.historial.push(cancion);
    return { cancion, nuevaVuelta };
  }

  /** Devuelve al principio del orden una canción que se preparó pero no llegó a sonar. */
  devolver(cancion) {
    const i = this.historial.lastIndexOf(cancion);
    if (i >= 0) this.historial.splice(i, 1);
    this.restantes.add(cancion.id);
  }
}
