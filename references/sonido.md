# Sonido

Los sonidos salen de la misma lista que la imagen: si mueves un texto o una escena, su sonido se mueve. No se colocan a mano.

## Sus efectos
Una carpeta por tipo, con uno o varios archivos (wav, mp3, flac, aif, m4a, ogg). Se van turnando para no repetir. Un tipo sin archivos usa uno **provisional** hecho por código.

| Carpeta | Suena en | Qué buscar |
|---|---|---|
| `texto/` | Cada palabra | Toques cortos y secos. Con subcarpetas (`texto/pop/`, `texto/tecla/`) cada frase usa una familia distinta |
| `golpe/` | Palabra gruesa, corte | Golpe grave corto |
| `barrido/` | Palabra gruesa, tarjetas, enviar | Swipe corto |
| `aire/` | Cortes y movimientos | Whoosh suave |
| `corte/` | Corte entre tomas | Chispa, obturador |
| `grave/` | Arranque, asentar una pantalla | Sub corto |
| `succion/` | Antes del `cierre` | Aire que se chupa |
| `camara/` | Silueta | Disparo de cámara |
| `subida/` | Antes del `circulo` | Riser de 1 a 2 s |
| `clic/`, `tecla/`, `pieza/`, `brillo/` | Pantallas | Clic, tecla, pieza que encaja, campanita |

El silencio inicial de cada archivo se quita solo. Los provisionales sirven para aprobar tiempos; para publicar suenan mejor efectos grabados con licencia.

## Niveles
Todo se mide contra la voz de la persona:
- Palabras: su pico queda 1 dB abajo del nivel medio de la voz, igual en todas las familias.
- Demás efectos: entre 13 y 25 dB abajo.
- Música: `db` contra la voz (−12) y baja 4.5 dB más mientras habla.
- Final: −14 LUFS con techo de −2 dB.

Si no se entiende la voz, baja `efectos_db` a −3 o la música a −16. Si los efectos casi no se notan, sube `efectos_db` a 3.
