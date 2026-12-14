# Decisiones técnicas

## 2026-12-14 — Fuente de audio: YouTube (modelo tipo Demus)

- **Requisitos:** gratis, música comercial, sin anuncios que se oigan, sonido con el iPhone bloqueado y mezclas.
- **Fuentes descartadas:**
  - Spotify: la cuenta compartida rompe sus normas, corta la reproducción a su dueño y no permite mezclas propias.
  - Comprar archivos: presupuesto 0 €.
  - SoundCloud y Audiomack: no tienen el catálogo comercial disponible para apps de terceros.
  - Fragmentos de Apple: solo se pueden usar para promocionar su tienda.
  - Web o PWA: el audio en segundo plano en iOS no es fiable (fallos de WebKit 198277 y 295518).
- **Elegida:** reproductor oficial incrustado de YouTube dentro de una app nativa mínima (WKWebView) con sesión de audio en segundo plano.
- **Condiciones aceptadas por el usuario:** reproducir en segundo plano va contra las normas de YouTube para desarrolladores. Es para uso exclusivamente personal y privado. No se descarga audio, no se quitan anuncios y no se rompen protecciones.
- **Riesgo:** YouTube puede cambiar algo y romperlo. La fuente de audio está aislada en el motor para poder cambiarla.

## 2026-12-14 — Datos de cada canción: YouTube + LRCLIB

- **Elección del vídeo:** solo canales oficiales del artista (o su canal "Topic"). Se rechazan remixes, directos, versiones con letra o aceleradas, y vídeos con invitados distintos a los de la ficha.
- **Letra sincronizada:** se usa la versión de LRCLIB cuya duración coincide (±2 s) con la del vídeo elegido. Si cubre menos del 70 % de la canción, se marca para revisar.
- **Estructura que se obtiene:** inicio de la voz, fin de la voz y repeticiones del estribillo.

## 2026-12-14 — Mezclas (versión 1)

- **Cómo se enlazan:** dos reproductores alternos. Se sale de la canción cuando acaba la voz y se entra en la siguiente justo antes de que empiece a cantar. El solape dura 3–12 s y usa un fundido de potencia constante.
- **Limitación conocida:** YouTube no da acceso al audio, así que no se puede cuadrar el ritmo golpe a golpe. Está pendiente investigar ajustes de velocidad y el BPM y la tonalidad a partir de los fragmentos de Deezer.

## 2026-12-14 — iPhone sin Mac

- **Compilación:** se hace en la nube (GitHub Actions, macOS) con XcodeGen y sale un .ipa sin firmar.
- **Instalación:** se firma con un Apple ID gratuito (Sideloadly o SideStore). Caduca a los 7 días; la renovación se puede automatizar con SideStore y Atajos.
