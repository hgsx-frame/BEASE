# Bease

[English](README.md) · **Español**

Bease es un launcher de escritorio gratuito para Windows 10 y 11 (x64). Desde una sola ventana abres tu juego, ajustas gráficos y controles, gestionas mods y partidas y juegas online. Tiene dos diseños, Snow y Solid, en español e inglés.

**Descarga:** [Bease-Setup.exe](https://github.com/hgsx-frame/BEASE/releases/latest/download/Bease-Setup.exe) · [todas las versiones](https://github.com/hgsx-frame/BEASE/releases)

Bease no contiene archivos del juego. Necesitas tu propia copia.

## Qué hace

- **Jugar** con ajustes de Series X o Series S, cerrar el juego y ver su estado. Puedes abrirlo o cerrarlo desde el mando (mantén L1+R1+L2+R2, o LB+RB+LT+RT, durante 5 segundos).
- **BEngine**, el motor propio de Bease, viene incluido desde la 1.0.7. Es una versión modificada de Darner (GPL-3.0), admite Menyoo y solo arranca con Bease abierto.
- **Otros launchers:** instala Larp More Better, Tequila o VIctory Bogdy desde las publicaciones de sus autores.
- **Ajustes:** editor de gráficos, lista completa de ajustes, perfiles y copias.
- **Controles:** teclado, ratón y mando de BEngine.
- **Mods:** instala un ZIP, un archivo o una carpeta, actívalos o desactívalos, bórralos con copia de seguridad y explora catálogos de mods.
- **Online:** salas de Menyoo Online con o sin trucos, amigos e invitaciones (con sesión de Discord), lista de servidores SixM y AmericasM. SixM y AmericasM necesitan un launcher que admitan; AmericasM no funciona con BEngine.
- **Rendimiento:** detección de tu PC, estimación, monitor en directo, solucionador de problemas y lista de apps abiertas que puedes cerrar.
- **Copias** de partidas y ajustes, con restauración.
- **Aspecto:** temas claro y oscuro, colores, fondos animados y sonidos.

## Instalar

1. Descarga `Bease-Setup.exe` de la [última versión](https://github.com/hgsx-frame/BEASE/releases/latest).
2. Ábrelo y acepta la licencia. La carpeta por defecto es `Bease` en tu Escritorio; puedes elegir otra. No pide permisos de administrador.
3. Si falta Visual C++ 2015-2022 x64, el instalador ofrece abrir la [descarga de Microsoft](https://aka.ms/vs/17/release/vc_redist.x64.exe). BEngine lo necesita.
4. Abre Bease y sigue el asistente. Para usar BEngine, entra en **Launchers** (en el diseño Snow es un apartado de la página **Actualizar**), pulsa **Usar** en su tarjeta y después **Descargar DLSS** (NVIDIA) o **Descargar FSR** (AMD). Esos archivos no vienen incluidos.

**¿Ya tienes la 0.7?** No ejecutes el instalador: actualiza desde dentro de Bease, en la página de actualizar. Bease se cierra, aplica la actualización y se vuelve a abrir.

## El aviso de SmartScreen de Windows

Bease **no está firmado**: no hay certificado de firma de código. Por eso Windows no puede saber quién publicó el archivo y puede mostrar "Windows protegió su PC". El aviso no significa que el archivo sea dañino, y tampoco que sea seguro.

Si decides abrirlo: comprueba que lo has descargado de `github.com/hgsx-frame/BEASE`, compara el SHA-256 y después pulsa **Más información** y **Ejecutar de todas formas**. No desactives el antivirus.

## Comprobar el SHA-256

Cada versión publica `SHA256SUMS.txt`. En PowerShell, en tu carpeta de descargas:

```powershell
Get-FileHash .\Bease-Setup.exe -Algorithm SHA256
```

El valor tiene que coincidir con la línea de `Bease-Setup.exe`. Si no coincide, no abras el archivo.

## Requisitos

- Windows 10 u 11 de 64 bits.
- Gráfica DirectX 12 con mesh shaders: NVIDIA RTX o AMD Radeon RX 6000 o superior, con 8 GB de memoria de vídeo o más. La configuración probada es NVIDIA RTX.
- 16 GB de RAM o más.
- Tu propia copia del juego.
- WebView2 (viene con Windows 11 y con Windows 10 actualizado). Si falta, Bease se abre con Edge o Chrome.

## A qué se conecta Bease

- GitHub y los servidores de los autores: actualizaciones y descarga de launchers. Archivos de DLSS y FSR cuando los pides, y archivos de Menyoo.
- Si activas Frame Warp con otro launcher, se descarga `nvngx_latewarp.dll` de NVIDIA desde una publicación de GitHub de terceros y se comprueba su SHA-256.
- Discord, Menyoo, SixM y los catálogos de mods cuando usas esas funciones.
- Un contador anónimo (`abacus.jasoncameron.dev`) que suma 1 cada vez que se abre Bease, y 1 si respondes a la pregunta "¿Te está gustando Bease?".
- Un servidor de estado de amigos: recibe si estás en el launcher, en la historia u online, y el nombre de la sala, bajo un identificador derivado de tu tarjeta de amigo.
- Cuando eres anfitrión de una sala, Bease puede añadir una regla al firewall de Windows y abrir el puerto en tu router (UPnP).

## Dónde están tus archivos

Bease guarda su configuración en la carpeta `datos`, dentro de la carpeta donde está instalado. BEngine guarda tus partidas, ajustes y mods en `%LOCALAPPDATA%\BeaseEngine`, que no se borra al actualizar ni al desinstalar Bease.

## VODKA

Bease no incluye ni descarga VODKA. Si ya tienes una copia instalada, sigue en la lista y puedes usarla o eliminarla. Tampoco incluye "VODKA Continued": hay avisos de posibles virus y no podemos comprobar que sea seguro.

## Licencia

**El launcher Bease es de código cerrado** desde la versión 1.0.7. Se usa gratis según [LICENSE.txt](LICENSE.txt). Las versiones hasta la 0.7 se publicaron con licencia MIT y siguen bajo MIT.

**BEngine es de código abierto** bajo GPL-3.0-or-later: su código fuente está en [hgsx-frame/BEngine](https://github.com/hgsx-frame/BEngine).

Los componentes de terceros conservan sus licencias: mira [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

Bease no está afiliado ni respaldado por el desarrollador o el editor del juego, ni por NVIDIA, AMD, Intel o Microsoft. Las marcas son de sus dueños. Úsalo bajo tu responsabilidad.

## Comunidad

[Discord](https://discord.gg/uRyqwdjZH) · [Propina opcional en Ko-fi](https://ko-fi.com/S2P42COIXY)
