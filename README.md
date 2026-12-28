# skill-hook-elchuja · skill para Claude

Edita el **inicio de tu video hablando a cámara**: el texto nace con cada palabra, la imagen se cierra a franja de cine, se abre un chat con IA, tus fotos llenan la pantalla en cuadrícula, tu marca aparece a tu alrededor y tu toma se aleja hasta quedar dentro de un editor. Cada cosa que se mueve lleva su sonido.

Hecha por [@elchuja](https://instagram.com/elchuja).

## Úsala sin leer nada más
1. [Descarga la skill](https://github.com/Chujachi-AI/skill-hook-elchuja/releases/latest/download/skill-hook-elchuja.zip).
2. Pásasela a Claude junto con tu video, en el chat o en Claude Code.

Claude la lee, prepara lo que falta y te enseña una muestra.

## Qué necesitas
- **Un video vertical tuyo hablando a cámara**, con buena voz. Los primeros 10 a 25 segundos son ideales.
- **Lo que quieras mostrar**, solo si lo mencionas: clips, 9 fotos, tu logo, tus colores.
- **Efectos de sonido y música propios** (opcional), con derecho a publicarlos.
- El chat de Claude con la ejecución de código activada, o [Claude Code](https://claude.com/claude-code) con Python 3.9 o más nuevo, ffmpeg y Chrome o Edge.

## Instalar en Claude Code desde GitHub
La forma fácil: abre Claude Code y pégale esto:

> Instálame la skill de https://github.com/Chujachi-AI/skill-hook-elchuja en ~/.claude/skills/skill-hook-elchuja y revisa que tenga lo necesario.

A mano:
```bash
git clone --single-branch https://github.com/Chujachi-AI/skill-hook-elchuja ~/.claude/skills/skill-hook-elchuja
pip install -r ~/.claude/skills/skill-hook-elchuja/requirements.txt
```
Y ffmpeg: `brew install ffmpeg` en Mac o `winget install Gyan.FFmpeg` en Windows. Reinicia Claude Code.

| Se instala | Para qué |
|---|---|
| numpy, opencv | Mover y mezclar la imagen y el sonido |
| pillow | Dibujar el texto |
| websocket-client | Pedirle a tu Chrome o Edge que dibuje las pantallas, sin abrir ventana |
| faster-whisper con `av<19` (opcional) | Saber en qué segundo dices cada palabra. La primera vez baja un modelo de voz de unos 0.5 GB; en el chat, uno de 130 MB |

## Cómo pedirlo
Abre Claude Code en la carpeta de tu video y escribe algo como:

- «Edita el hook de `mi_video.mp4`. Cuando digo *mis dibujos*, pon la cuadrícula con las fotos de la carpeta `fotos`.»
- «Ponle texto que salga con mi voz y efectos de sonido a los primeros 12 segundos.»
- «Que se abra un chat con IA donde se escribe *ayúdame a ordenar mi semana*.»

Claude te enseña 5 segundos de muestra. Si te gustan, hace el video completo.

## Tus sonidos
Trae efectos sencillos hechos por código para que funcione desde el primer día. Son **provisionales**: para publicar, pon los tuyos en una carpeta por tipo (`texto`, `golpe`, `aire`…). La lista está en [`references/sonido.md`](references/sonido.md).

## Qué no incluye
- Música, efectos de sonido grabados ni clips.
- Guion: edita lo que ya grabaste.
- Corrección de color.
- Recorte automático de tu silueta: si quieres ese detalle en el cierre a franja, dale un PNG sin fondo. Sin él, destella toda la franja.

## Tus archivos
Con Claude Code todo se procesa en tu compu; en el chat, en el espacio de esa conversación. Tu video original no se modifica. Los archivos temporales quedan en `_trabajo`, junto a tu config; puedes borrarla cuando termines.

Código con licencia MIT. La tipografía Manrope tiene licencia OFL (`assets/fuentes/OFL-Manrope.txt`).
