# Bease — historial de cambios

🌐 [English](CHANGELOG.md) · **Español**

## v0.4.0 - 2026-12-19

- Opción **Activar cheats** por sala al crear una sala online (desactivada por defecto).
- Solucionador: botón que pone los ajustes recomendados en los errores con arreglo automático.
- Apodos para los amigos (y el tuyo), sincronizados con Menyoo.
- Avisos propios de Bease en la esquina inferior derecha.
- Menú de Menyoo con el estilo de Bease.
- Amigos: en Discord se ve si cada amigo está jugando la historia, en una sala Bease o solo en el launcher.
- Amigos de Bease: si el amigo tiene Discord enlazado, ahora se ve su foto de perfil en la lista.
- Invitar a sala por Discord: el botón se desactiva un instante al enviarla para que no se duplique.
- Salas dedicadas: hueco reservado de 2 minutos para reconectar sin perder la partida si se corta la conexión.
- Inicio: el botón de Cheats mide ahora lo mismo que Jugar, y el aviso «Todo en orden» tiene su propio recuadro a la derecha.
- Arreglado: el botón de Jugar se salía del marco del selector de perfil en algunos monitores.
- **Si actualizas desde la 0.3.7:** cierra Bease después de pulsar actualizar para que se aplique.

## ?? En desarrollo (despu?s de la v0.3.7)

> Cambios ya integrados en el ?rbol de trabajo y ronda en curso. La numeraci?n de la pr?xima versi?n se confirmar? al publicar el `.exe` ?nico.

### Ronda ?siguientes-cambios? (19/12/2026)
- Pasos del lanzador de lanzamiento sin verdes ni naranjas: azul del tema con contraste ?4.5:1.
- Dos temas nuevos solo de GUI: **Rosa chicle** y **Verde lima** (el overlay de VODKA mantiene sus 2 temas blanco/negro).
- Part?culas de Navidad a 60 fps (acumulador, dt limitado, pausas con pesta?a oculta/blur/reduced-motion, sin bucles duplicados).
- Monitor: avisos y errores clave clasificados y solucionador de problemas con acciones directas.
- Bot?n **Sugerencias** junto a ?Cerrar app? ? https://discord.gg/uRyqwdjZH; bot?n de Ko-fi intacto.
- Instalar mods directos: ZIP, archivo suelto o carpeta completa.
- Exportar configuraci?n a ZIP (`settings.ini`, `prefs.json`, `config.json`, `manifest.json`, sin secretos ni logs).
- Migrar configuraci?n desde VODKA o MioLauncherVI: detecci?n autom?tica o carpeta elegida, vista previa, backup e idempotencia.
- Invitar amigos: RPC `ACTIVITY_INVITE_USER` de Discord con fallback a copiar el c?digo de sala.
- Verificaci?n: E2E 560/560, backend 71/71, frontend 222/222, regresiones 135/135 online y 110/110 mods webs.

### Ronda ?Tequila?Bease? (en curso)
- Adopci?n del motor **Tequila v0.4.1** (GPL-3.0-or-later) renombrado y redise?ado como Bease.
- Nuevo modelo de apariencia: **modo** Claro / Oscuro ? **color de interfaz** Rosa (`#f26bd0`) / Verde (`#83ff1f`) / Azul (predeterminado).
- Iconos nuevos por color y modo (SVG locales, sin CDN).
- Animaci?n fade al cambiar de tema (~150?250 ms, respeta `prefers-reduced-motion`).
- Asistente con la opci?n seleccionada marcada visualmente y accesible.
- Ventana fija: sin maximizar, sin redimensionar y sin pantalla completa.
- Part?culas de Navidad a 60 fps en el motor nuevo.
- Overlay de VODKA intacto: `bease-dark` solo en modo oscuro; `bease` en el resto.

## v0.3.7 - 2026-12-18 - VODKA incluido con overlay Bease, Mods, asistente, tema oscuro y rendimiento
- VODKA incluido en Bease: instálalo todo de una (vodka.exe recompilado con overlay estilo Bease, runtimes y lanzadores Series X / Series S) desde el asistente o desde Novedades.
- Overlay de VODKA estilo Bease (opción 2, embebido en vodka.exe): intro/splash al abrir el menú F10, ventana «BEASE | Settings», esquinas redondeadas, banda de selección tipo píldora y tema oscuro pizarra con relieve, letras blancas con bloom y dorados brillantes.
- Nueva pestaña Mods: plugins .asi/.dll y carpetas de la carpeta mods de VODKA; activar/desactivar, instalar ZIP y borrar guardando copia. Bloqueado mientras VODKA está abierto.
- Partidas guardadas en Copias: exportar a ZIP, importar con copia automática de las actuales y abrir la carpeta.
- Asistente de primera apertura en 5 pasos: carpetas del juego y de VODKA, partidas, tema/fuentes/sonido, componentes del PC con rendimiento estimado y perfil recomendado. Se puede reabrir desde Ajustes.
- Tema oscuro pizarra con relieve y bloom, 4 paquetes de fuentes (Snow, Moderna, Clásica, Mono) y 3 paquetes de sonido (Snow, Cristal, Retro 8-bit) en Ambiente y en el asistente.
- Rendimiento estimado según tu hardware real (GPU, VRAM, CPU y RAM) para Series X y Series S en 1080p, 1440p y 4K.
- Perfiles recomendados Series X (el estable usado, stream budget 2600) y Series S (el usado antes, stream budget 3200), aplicables con un clic y copia de settings.ini.
- Actualización de Bease y de VODKA desde el mismo manifiesto: Bease se descarga, se aplica al cerrarse y se vuelve a abrir; VODKA se actualiza conservando mods, ajustes y partidas.
- Los lanzadores ya no llevan LARP_OVERLAY_THEME: el tema del overlay (bease o bease-dark) lo pasa Bease al lanzar.
- Ventana «Bease · VODKA Control 0.3.7». El modo online queda para más adelante.

## v1.0.0 - 2026-12-18 - Edición final portable (sustituida por la 0.3.7)
- Paquete portable: incluye Python embebido y todo lo necesario; se abre con doble clic en cualquier Windows 10/11 sin instalar nada.
- Icono de la barra de tareas corregido: icono propio en todos los tamaños (16 a 256 px) y aplicación directa sobre la ventana.
- Carpeta de VODKA detectada y configurable en Ajustes: funciona aunque VODKA esté en otra ruta.
- Popup de valoración en el 4.º o 5.º arranque: «¿Te está gustando Bease?» con Sí / No y contador anónimo compartido.
- Interfaz más limpia: fuera tarjetas y textos innecesarios; Novedades más simple.
- Actualizaciones integradas contra el repositorio oficial y exportación de logs para soporte.

## v0.2.0 - 2026-12-18 - Snow Edition: la ventana se viste de invierno
- Barra de título propia con arrastre nativo, minimizar, maximizar/restaurar y cerrar; la ventana ya no usa el marco de Windows.
- Icono propio de Bease (copo blanco sobre cuadrado azul) en la ventana, la barra de tareas y la pestaña.
- Intro animada al abrir: copo girando, letras BEASE, SNOW EDITION en oro animado y barra de carga; se puede saltar con un clic.
- Modo navideño completo: guirnalda con bombillas y bolas, gorro de Papá Noel, árbol en la barra, regalos, estrella fugaz y destellos dorados; se puede desactivar.
- Sonidos sintetizados distintos para hover, clic, pestañas, interruptores, desplegables, guardar, error, lanzar y detener; volumen y prueba de sonido en el popover Ambiente.
- Nieve con profundidad, viento y copos dorados en Navidad, con opción de apagarla.
- Animación de lanzamiento: velo con anillos, pasos (preparar, arrancar, esperar proceso), barra de progreso, confeti y resultado correcto o de error.
- Nueva pestaña Config libre con los 126 ajustes del menú F10 de VODKA, buscador, filtros (Todos, Menú F10, Sin probar, Modificados) y grupo plegable.
- Editor de texto completo de settings.ini con validación, avisos de claves desconocidas o valores raros y copia de seguridad automática.
- Menús desplegables propios con cristal, relieve 3D, teclado, búsqueda por letra y sonido; fuera los select nativos.
- Exportar logs a un ZIP en Documentos\Bease exportaciones con logs, settings.ini, lanzadores, preferencias, versión, estado y resumen del sistema.
- Ajustes visuales: letra del título más gruesa, SNOW EDITION en oro animado, botones 3D, pestañas con indicador deslizante, tarjetas con luz e inclinación suave.
- Actualizaciones contra el repositorio hgsx-frame/BEASE con manifiesto version.json y botón de descarga.

## v0.1.0 - 2026-12-18 - Primera nevada de Bease
- Interfaz con tema de nieve: blanco, gris y azul fuerte, botones 3D, pestañas animadas y copos en movimiento.
- Inicio: lanzar VODKA en Series X o Series S, detener el juego y ver estado en vivo (fps base, presentados, VRAM y reflejos).
- Ajustes: edita settings.ini con validación y copia de seguridad automática; bloqueado mientras VODKA está abierto.
- Monitor: gráfica de fps, VRAM frente a presupuesto, margen, nivel de presión, DLSS, reflejos de agua y errores.
- Copias: historial de backups de settings.ini con restauración en un clic.
- Novedades: historial de cambios y comprobación de actualizaciones contra un manifiesto version.json en un repo git.
