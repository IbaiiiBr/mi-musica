# Instalar "Mi música" en el iPhone (gratis, sin Mac)

Apple solo deja instalar apps de fuera de la App Store firmándolas con tu Apple ID. Con una cuenta gratuita, esa firma dura **7 días**. Para no depender del PC cada semana usaremos **SideStore**: una app que se instala una vez desde el PC y después renueva la firma desde el propio iPhone.

Fuente: documentación oficial de SideStore (docs.sidestore.io), consultada el 14/12/2026.

## Qué necesitas

- iPhone con código de desbloqueo e **iOS 15 o superior**.
- Tu PC con Windows (solo para la primera instalación) y el cable USB del iPhone.
- Wi-Fi (SideStore no funciona con datos móviles para instalar o renovar).
- Tu Apple ID. Se puede usar uno secundario, que es lo más recomendable.

## Paso 1 — En el PC (una sola vez)

1. Instala **iTunes desde la web de Apple**: https://www.apple.com/itunes/download/win64. La documentación recomienda esta versión antes que la de Microsoft Store. Si no funciona, prueba la app "Apple Devices" de Microsoft Store.
2. Instala **iloader**, el programa que pone SideStore en el iPhone: https://github.com/nab138/iloader/releases/latest/download/iloader-windows-x64.msi

## Paso 2 — En el iPhone (una sola vez)

1. Instala **LocalDevVPN** desde la App Store. Es gratis y crea una VPN local, solo dentro del propio iPhone, que SideStore necesita.
2. Ábrela y pulsa **Connect**. Si pide "Allow VPN Configurations", pulsa **Allow** y pon tu código.

## Paso 3 — Instalar SideStore (con el iPhone conectado al PC por cable)

1. Conecta el iPhone al PC. Si el iPhone pregunta "¿Confiar en este ordenador?", pulsa **Confiar** y pon el código.
2. Abre **iloader** en el PC.
3. Inicia sesión con tu Apple ID. Este paso lo haces tú; distingue mayúsculas y minúsculas.
4. Selecciona tu iPhone.
5. Pulsa **Install SideStore (Stable)** y espera a que diga que ha terminado.

## Paso 4 — Activar SideStore en el iPhone

1. **Ajustes → General → VPN y gestión de dispositivos** → en "App de desarrollador" toca tu Apple ID → **Confiar**.
2. Si tu iOS lo pide (iOS 16 o superior): **Ajustes → Privacidad y seguridad → Modo de desarrollador** → activar. El iPhone se reiniciará y después confirmas que quieres activarlo.
3. Abre **LocalDevVPN** → **Connect**.
4. Abre **SideStore** e inicia sesión con el mismo Apple ID.
5. Ve a **My Apps** y toca el contador **7 DAYS** que hay junto a SideStore. Si pregunta por el certificado, responde **Yes** o **Refresh Now**.
6. Importante: haz este primer refresco **antes** de instalar ninguna otra app.

## Paso 5 — Instalar "Mi música"

1. Descarga el archivo `MiMusica.ipa`. Claude te dará el enlace o lo dejará en la carpeta del proyecto. Pásalo al iPhone, por ejemplo guardándolo en la app Archivos (iCloud Drive) o por AirDrop.
2. Con **LocalDevVPN** conectado y en Wi-Fi, abre SideStore → **My Apps** → botón **+** (arriba) → elige `MiMusica.ipa`. *(No he podido confirmar este botón en la documentación oficial; es como funciona AltStore, en el que se basa SideStore. Si no lo ves, dímelo.)*
3. Espera a que se instale. Aparecerá "Mi música" en la pantalla de inicio.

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
