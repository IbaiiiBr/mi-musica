# Instalar "Mi música" en el iPhone (gratis, sin Mac)

Apple solo deja instalar apps de fuera de la App Store firmándolas con tu Apple ID. Con una cuenta gratuita, esa firma dura **7 días**. Para no depender del PC cada semana usaremos **SideStore**: una app que se instala una vez desde el PC y después renueva la firma desde el propio iPhone.

Fuente: documentación oficial de SideStore (docs.sidestore.io) y de iloader (github.com/nab138/iloader), consultadas el 14/12/2026.

## Qué necesitas

- iPhone con código de desbloqueo e **iOS 15 o superior**.
- Tu PC con Windows (solo para la primera instalación) y el cable USB del iPhone.
- Wi-Fi (SideStore no funciona con datos móviles para instalar o renovar).
- Tu Apple ID. Se puede usar uno secundario, que es lo más recomendable.

## Paso 1 — En el PC (una sola vez) — HECHO por Claude el 14/12/2026

Ya instalados y comprobados: iTunes 12.13.12.3 (web de Apple, firma de Apple válida), Apple Mobile Device Support (servicio en marcha) e iloader 2.4.5 (huella SHA-256 igual a la publicada en GitHub). La app compilada está en `build-ipa\MiMusica.ipa`.

Para abrir iloader: menú Inicio → escribe **iloader**. Se puede poner en español en sus ajustes.

## Paso 2 — En el iPhone (una sola vez)

1. Instala **LocalDevVPN** desde la App Store. Es gratis y crea una VPN local, solo dentro del propio iPhone, que SideStore necesita.
2. Ábrela y pulsa **Connect**. Si pide "Allow VPN Configurations", pulsa **Allow** y pon tu código.

## Paso 3 — Instalar SideStore (con el iPhone conectado al PC por cable)

1. Conecta el iPhone al PC. Si el iPhone pregunta "¿Confiar en este ordenador?", pulsa **Confiar** y pon el código.
2. Abre **iloader** en el PC.
3. (Opcional) Ajustes de iloader → **Idioma** → Español. Los nombres de abajo son los de iloader en español.
4. En **Apple ID**, inicia sesión con tu correo y contraseña de Apple. Este paso lo haces tú. Si pide un código, es el que te llega al iPhone.
5. En **Dispositivos**, elige tu iPhone (si no sale, **Actualizar dispositivos**).
6. En **Instaladores**, pulsa **SideStore (Estable)** y espera a "¡SideStore instalado!".

## Paso 4 — Activar SideStore en el iPhone

1. **Ajustes → General → VPN y gestión de dispositivos** → en "App de desarrollador" toca tu Apple ID → **Confiar**.
2. Si tu iOS lo pide (iOS 16 o superior): **Ajustes → Privacidad y seguridad → Modo de desarrollador** → activar. El iPhone se reiniciará y después confirmas que quieres activarlo.
3. Abre **LocalDevVPN** → **Connect**.
4. Abre **SideStore** e inicia sesión con el mismo Apple ID.
5. Ve a **My Apps** y toca el contador **7 DAYS** que hay junto a SideStore. Si pregunta por el certificado, responde **Yes** o **Refresh Now**.
6. Importante: haz este primer refresco **antes** de instalar ninguna otra app.

## Paso 5 — Instalar "Mi música"

**Forma más sencilla (por cable, desde el PC):** iloader tiene la opción "Import any IPA" (sale en su página oficial).
1. Con el iPhone conectado por cable y seleccionado en iloader, pulsa **Importar IPA**.
2. Selecciona `C:\IBAI\Negocios\Spotify gratis\build-ipa\MiMusica.ipa`.
3. Espera a que termine. Aparecerá "Mi música" en la pantalla de inicio.
*(Nombre del botón sacado de la traducción oficial de iloader 2.4.5; no lo he visto en pantalla. Si no coincide, hazme una captura.)*

**Forma alternativa (desde SideStore):** pasa `MiMusica.ipa` a la app Archivos del iPhone (por ejemplo, por iCloud Drive) y, con LocalDevVPN conectado y en Wi-Fi, SideStore → **My Apps** → botón **+** → elige el archivo. Así SideStore la renueva junto a sí mismo cada semana. Es lo que usaremos cuando automaticemos la renovación.

## Renovación cada 7 días

- SideStore renueva las apps en segundo plano cuando puede. También puedes abrir SideStore y tocar el contador de días.
- Hace falta **Wi-Fi + LocalDevVPN conectado** en el momento de renovar.
- Más adelante dejaremos una automatización de Atajos que lo haga sola una vez por semana.
- Límite de la cuenta gratuita: 3 apps a la vez (contando SideStore) y 10 apps distintas por semana.

## Si algo falla

- "Pairing file invalid" o error 1006: conecta el iPhone al PC, abre iloader → **Delete Stored Pairing** → selecciona el iPhone → **Confiar** en el iPhone → **Manage Pairing File** → **Place** junto a SideStore. Debe salir "Pairing file placed successfully!".
- Si algo no cuadra con estos pasos, no improvises: dímelo y lo miramos.

---

# Prueba que tienes que hacer con la app instalada

Pon el volumen a tu gusto: estas pruebas sí son para escucharlas.

1. **Abre la app y toca Gasolina.** ¿Suena? ¿Sale algún anuncio antes?
2. **Bloquea el iPhone y guárdalo en el bolsillo 2–3 minutos.** ¿Sigue sonando sin cortes?
3. **Con el iPhone bloqueado, mira la pantalla de bloqueo.** ¿Aparece "Gasolina – Daddy Yankee"? ¿Funcionan pausa, play y siguiente?
4. **Deja que llegue el final de Gasolina con el iPhone bloqueado.** ¿Entra Danza Kuduro mezclada (las dos a la vez unos 10 s)? ¿Suena bien la transición?
5. **Desactiva "Mezclas" y salta al final de una canción.** ¿Empieza la siguiente sin hueco?
6. **Prueba "Aleatorio"** y salta un par de canciones.
7. Al terminar, **haz una captura de pantalla de la parte de abajo de la app** (el registro con letra pequeña) y dime qué pasó en cada punto.
