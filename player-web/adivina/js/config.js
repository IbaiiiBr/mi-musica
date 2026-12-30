// Ajustes generales del juego. Cambia aquí las duraciones sin tocar el resto del código.
export const CONFIG = {
  // Duración del fragmento inicial (segundos).
  fragmentSeconds: 1,
  // Segundos que añade cada pulsación de "+2 segundos".
  extraSeconds: 2,
  // Número máximo de veces que se puede pulsar "+2 segundos" (1 + 4×2 = 9 s como máximo).
  maxExtras: 4,
  // Por equipos: segundos para responder cada tema y para el intento de robo.
  segundosTurno: 120,
  segundosRobo: 60,
  // Modos de cantar: segundos de cada escucha.
  segundosCanto: 12,
  // Fundido mínimo (s) al principio y final de cada fragmento para evitar chasquidos.
  // Está DENTRO del fragmento: dura exactamente fragmentSeconds.
  clickFade: 0.010,
  // Ruta de la biblioteca musical.
  libraryUrl: 'data/canciones.json',
  // Intermediario local hacia la API pública de Deezer.
  trackApi: (id) => `/api/track/${id}`,
  // En el ordenador (JUGAR.bat) se usa el intermediario; publicado como web, se pregunta a Deezer directamente (JSONP).
  usarIntermediario: ['localhost', '127.0.0.1'].includes(location.hostname),
  trackJsonp: (id) => `https://api.deezer.com/track/${id}?output=jsonp`,
  // Tiempo máximo de espera de cada petición de red (ms) antes de darla por fallida.
  trackTimeoutMs: 6000,
  audioTimeoutMs: 12000,
};
