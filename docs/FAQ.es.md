# ❓ Preguntas frecuentes

🌐 [English](FAQ.md) · **Español**

> ⚠️ **VODKA ha sido retirado** por una reclamación de copyright (DMCA) y ya no se puede descargar. Bease no lo incluye ni lo instala. Puedes instalar otros launchers (Larp More Better, Tequila, VIctory Bogdy) desde la página **Launchers**; si ya tenías VODKA instalado, sigue funcionando.

### 🧊 ¿Qué es Bease?
El launcher definitivo: una app de escritorio gratuita para Windows 10/11 (x64) con interfaz propia para lanzar tu juego con perfiles listos, ajustar la imagen, monitorizar fps y VRAM, gestionar mods y partidas, copias de seguridad, online con Menyoo DX12 y amistades, todo en un sitio. Está migrando su motor a **Tequila v0.4.1** (renombrado y rediseñado como Bease).

### 💸 ¿Es gratis?
Sí. Bease es gratis y sin funciones de pago. La propina por Ko-fi es completamente opcional.

### ⚠️ ¿Por qué Windows me avisa al abrir el `.exe`?
Porque el `.exe` va **sin firmar**: no hay certificado de código comercial. Windows SmartScreen avisa de ejecutables nuevos sin reputación. Pulsa **«Más información» → «Ejecutar de todas formas»** solo si lo has descargado de los Releases oficiales de GitHub. La firma no garantiza que un programa sea seguro; descarga siempre del repo oficial.

### 📦 ¿Cuándo estará el `.exe` único?
El formato acordado es un único `Bease.exe` sin firmar descargado de GitHub Releases. Todavía está en preparación (ronda «bease-exe»); mientras tanto la versión 0.3.7 se distribuye como ZIP portable con `Abrir Bease.cmd`. Ver [`BUILD_EXE.md`](BUILD_EXE.es.md).

### 🔄 ¿Cómo se actualiza Bease?
Desde **Novedades → Comprobar actualizaciones**: Bease lee `version.json` de este repositorio y muestra las novedades de Bease. En la versión ZIP, la actualización se aplica al cerrarse y Bease se reabre solo. Con el `.exe` único, el actualizador descargará el nuevo ejecutable de GitHub Releases y lo aplicará sin reinstalar nada.

### 🎮 ¿Bease incluye el juego?
No. Bease **no incluye** archivos, código, assets ni partidas del juego. Necesitas tu propia copia del juego. Tampoco está afiliado a los desarrolladores ni editores del juego.

### 🍾 ¿Qué ha pasado con VODKA?
Se ha retirado por una reclamación de copyright (DMCA) y ya no se puede descargar. Bease no lo incluye ni lo instala. Puedes instalar Larp More Better, Tequila o VIctory Bogdy desde la página **Launchers**. Una copia de VODKA que ya tengas instalada sigue funcionando.

### 🧩 ¿Qué es Tequila y qué cambia?
**Tequila v0.4.1** es un runtime D3D12 y launcher propio (GPL-3.0-or-later) que Bease está adoptando como nuevo motor, renombrado y rediseñado como Bease. Trae además un nuevo modelo de apariencia (Claro/Oscuro × Rosa `#f26bd0` / Verde `#83ff1f` / Azul predeterminado), iconos nuevos por color y modo, animación fade al cambiar de tema, selección visible en el asistente y ventana fija sin maximizar ni pantalla completa. Esta adopción está **en curso** en la ronda «Tequila→Bease».

### 🎨 ¿Qué temas tiene Bease?
Ahora mismo: **Claro**, **Oscuro**, **Rosa chicle** y **Verde lima**. Con el rediseño Tequila→Bease pasará a dos ejes: **modo** Claro / Oscuro y **color de interfaz** Rosa / Verde / Azul (predeterminado).

### 🌐 ¿Cómo juego online?
Desde la pestaña **Online** (Menyoo): necesitas **cuenta de Discord** y **Menyoo DX12 4.3.1** instalado (Bease lo instala en `mods` desde Novedades/Online). Crea o únete a una sala con código. Para invitar a un amigo, usa **Invitar amigos** (envía la invitación por Discord o copia el código de sala). En **Amigos** puedes añadir amigos Bease (`bease1.…`) y crear salas privadas.

### 👥 ¿Funciona invitar amigos?
La invitación se envía por Discord RPC (`ACTIVITY_INVITE_USER`) y, si falla, Bease copia el código de sala para pasarlo a mano. Está verificado con mocks y pruebas automáticas; la prueba real con dos cuentas de Discord está pendiente de confirmación por el usuario.

### 🧩 ¿Puedo instalar mods que no sean ZIP?
Sí. En **Mods** puedes instalar un **ZIP**, un **archivo suelto** (`.asi`, `.dll`, `.ini`…) o una **carpeta** completa con subcarpetas. También puedes explorar catálogos de ViceMods y PortWatch; si una descarga no está permitida, solo se muestra vista previa o enlace.

### 💾 ¿Puedo llevarme mis ajustes o pasarme desde otro launcher?
Sí. En Ajustes puedes **exportar la configuración** a un ZIP (`settings.ini`, `prefs.json`, `config.json`, `manifest.json`, sin secretos ni tokens) y **migrar la configuración** desde VODKA o MioLauncherVI (detección automática o eligiendo la carpeta). Se muestra una vista previa y se aplica solo lo válido con backup previo.

### 🖥️ ¿Qué PC necesito?
Windows 10/11 x64, WebView2, GPU DirectX 12 (mínimo NVIDIA RTX o AMD RX 6000+ con 8 GB+ de VRAM), 16 GB de RAM (32 GB ideal) y espacio en disco. En el equipo de verificación (RTX 4060 8 GB, Ryzen 7 5800X, 32 GB) la estimación de Bease y el rendimiento real están en [`PERFORMANCE.md`](PERFORMANCE.es.md).

### 🔊 ¿Hay telemetría?
No. Bease solo usa la red para lo necesario: actualizaciones (GitHub), Discord (login/invitaciones), relés Menyoo y catálogos de mods webs autorizados. La encuesta de valoración del 4.º/5.º arranque solo suma 1 a un contador anónimo, sin datos personales.

### 💬 ¿Dónde propongo ideas o reporto fallos?
- 💡 Sugerencias y avisos: https://discord.gg/uRyqwdjZH (también botón **Sugerencias** en el pie de la app)
- 🐞 Bugs: https://github.com/hgsx-frame/BEASE/issues
