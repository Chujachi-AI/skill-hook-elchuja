---
name: skill-hook-elchuja
description: 'Edita por código los primeros segundos (el hook) de un video vertical donde alguien habla a cámara, por @elchuja; texto encimado que nace con cada palabra, cierre a franja de cine con silueta, círculo que se abre a un chat con IA, cuadrícula con sus imágenes, tarjetas de su marca, alejarse hasta un editor de video y un efecto de sonido por evento. Úsala cuando digan «edita mi hook», «edita el inicio de mi video», «hazme un hook como el de elchuja», «ponle texto que salga con mi voz», «que se abra un chat con IA en mi video», «que mis fotos salgan en cuadrícula», «que mi video se aleje y quede dentro de un editor», «ponle efectos de sonido a mi reel», «edit my hook», «animated captions with sound effects». Necesita un video con voz. No escribe guiones ni corrige color.'
---

# Hook a cámara · por @elchuja

**Lo esencial**
- Entra: un video de la persona hablando a cámara. Sale: MP4 vertical 1080×1920 con sonido a −14 LUFS.
- **La voz manda.** Cada palabra, corte y movimiento cae en el segundo en que se dice, y cada uno lleva su sonido.
- Una pantalla (chat, cuadrícula, marca, editor) solo entra si la persona **está diciendo eso**. No metas las cuatro por meter.
- **Muestra de 5 s antes del video completo.** Sin su OK no hay final.
- Todo sale de un `config.json`. No edites los scripts para hacer un video.

## 0 · Revisa el entorno
```bash
python3 -c "import numpy, PIL, cv2, websocket; print('ok')"   # Windows: python
ffmpeg -version
```
Si falta algo, dile qué es y pídele permiso antes de instalar: `pip install -r requirements.txt` (carpeta de esta skill); ffmpeg con `brew install ffmpeg` o `winget install Gyan.FFmpeg`. Las pantallas se dibujan con el Chrome o Edge que ya tenga; si está en otro lugar, usa la variable `CHROME_PATH`. En lo que sigue, `S` es la carpeta de esta skill.

## 1 · Pide solo lo que cambia el video
1. El video a cámara (el original no se toca).
2. Qué quiere mostrar cuando lo menciona: clips o fotos de apoyo, 9 imágenes para la cuadrícula, su nombre, colores y logo para las tarjetas, la frase para el chat.
3. Sus efectos de sonido y su música, si tiene y puede publicarlos. Si no, avísale que van efectos **provisionales** hechos por código.

Trabaja en una carpeta propia del proyecto, no dentro de la skill.

## 2 · Palabras con su segundo
Crea `config.json` con `video` (y `tramos` si hay pausas o errores que quitar) y luego:
```bash
python3 S/scripts/palabras.py config.json --idioma es      # opcional; pide pip install faster-whisper
```
La primera vez **baja un modelo de voz de internet** (0.5 GB): pregunta antes. Si no quiere, escribe los segundos a mano con `palabra@1.24`. Los segundos siempre son los del video **ya cortado** por `tramos`: si cambias los tramos, repite este paso.

## 3 · Mira su cuadro y escribe el config
```bash
python3 S/scripts/hook.py cuadro config.json --t 1.5 --salida cuadro.png
```
Ábrelo y anota dónde está la cara (`estilo.cara`) y dónde cabe el texto sin taparla. Parte de `assets/config_ejemplo.json`; cada clave está en `references/config.md` y qué pantalla va con qué frase, en `references/tramo.md`.
```bash
python3 S/scripts/hook.py revisa config.json               # corrige todo ERROR y lee cada aviso
python3 S/scripts/hook.py hoja config.json --t 0.8,2.1,3.4 # cuadros ya editados: míralos tú primero
```

## 4 · Muestra y final
```bash
python3 S/scripts/hook.py muestra config.json --de 0 --dura 5
python3 S/scripts/hook.py final config.json                # solo con su OK
```
Las pantallas son lo más lento. Con `--muestras 1` sale más rápido y sin desenfoque de movimiento.

## 5 · Antes de entregar
- El texto no tapa la cara y se lee sobre lo que tiene detrás.
- Ninguna palabra aparece antes de decirse.
- Cada pantalla coincide con lo que se dice.
- Se escucha la voz por encima de todo. Ajustes en `references/sonido.md`.
- Dile qué efectos quedaron provisionales y que no se incluyó música si no la dio.

Dos intentos fallidos con lo mismo: para y pregúntale con la hoja de cuadros enfrente.
