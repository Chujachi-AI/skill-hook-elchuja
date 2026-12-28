# config.json

Rutas relativas al config. Tiempos en segundos del video ya cortado.

## General
| Clave | Qué es | Si no la pones |
|---|---|---|
| `video` | Video con voz. El HDR del iPhone se convierte a color normal | obligatoria |
| `salida` | MP4 final | `hook.mp4` |
| `tramos` | `[[1.2, 6.8], [8.0, 15.5]]`: partes del original que se quedan | todo |
| `hasta` | Termina ahí el video | el final |
| `encuadre` | `[x, y]` de 0 a 1: qué parte se conserva si no es 9:16 | `[0.5, 0.5]` |
| `fps` | Cuadros por segundo | 30 |
| `palabras` | Archivo de `palabras.py` o lista `[["hola", 0.4], …]` | reparte el texto sin pegarlo a la voz |
| `zoom` | `[[1.2, 1.12], [2.4, 1]]`: segundo y acercamiento | alterna 1.07 y 1 en cada corte de `tramos` |
| `sonidos` | Carpeta con sus efectos | provisionales |
| `musica` | `{"archivo": "x.mp3", "inicio": 30, "db": -12}` | sin música |
| `efectos_db` | Sube o baja todos los efectos | 0 |
| `lufs` | Volumen final | −14 |
| `trabajo` | Carpeta de archivos temporales | `_trabajo` |

`estilo`: `cara` `[x, y]` del centro de la cara en 1080×1920 (`[540, 700]`), `acento`, `oscuro`, `papel` (colores `#rrggbb`), `fuente_ligera` y `fuente_gruesa` (`.ttf`/`.otf`; por defecto Manrope).

## textos
`{"de": 0, "a": 1.9, "zona": "pecho", "t": "de hacer / *cosas que me / cuesten *trabajo"}`

En `t`: ` / ` renglón nuevo · `*gruesa` · `~encendida` · `-palabra` se dice pero no se escribe · `=IA` cambia lo que oyó la transcripción · `palabra@1.24` segundo a mano. Las palabras siguen el orden de la transcripción; si no coinciden, `revisa` dice cuál.

- `zona`: `pecho`, `izquierda`, `derecha`, `centro` (sobre tomas), `arriba`, `abajo`. O fíjala con `x`, `y` (línea base del último renglón) y `alinea` (`i`, `c`, `d`).
- `tam` multiplica el tamaño; `aire` separa renglones; `"modo": "cambia"` muestra una palabra a la vez.
- Dos textos pueden estar a la vez, por ejemplo uno a cada lado.

## escenas
Todas llevan `tipo`, `de` y `a`, y no se enciman. Donde no hay escena se ve a la persona.

- **`toma`**: `archivo` (video o foto), `inicio`, `luz` (0.6; más bajo = más oscuro), `x` / `y` de 0 a 1 para el recorte, `entra` (`corte`, `cierre`, `circulo`), `silueta`.
- **`chat`**: `frase` (obligatoria), `modo` (`tecleo` escribe letra por letra; `dictado` pone cada palabra cuando se oye, con la onda de su voz), `saludo`, `ayuda`, `clic` y `enviar` (segundos), `respuesta` (título y hasta 3 pasos), `resultado` (`{"titulo": "…", "imagen": "plan.png"}`; sin imagen dibuja una hoja genérica), `entra`.
- **`cuadricula`**: `imagenes`, idealmente 9 y verticales. Se recortan a 9:16.
- **`marca`**: `tarjetas` (hasta 5) y `dibujo`. Cada tarjeta lleva `texto`, `colores` (lista) o `imagen` (`"ajuste": "contener"` para logos), y opcionales `fondo`, `color`, `x`, `y`, `ancho`, `alto`. `dibujo` es un `.svg` de trazos; se acomoda con `dibujo_x`, `dibujo_y` y `color_dibujo`.
- **`editor`**: `proyecto` (título) y `etiquetas` (4 nombres de clips; por defecto salen de los textos). El texto de esa escena va dentro del video.

Usa solo marcas, logos e imágenes que la persona pueda publicar.
