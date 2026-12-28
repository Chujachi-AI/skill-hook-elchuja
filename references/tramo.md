# Qué pieza va con qué frase

| Lo que se dice | Pieza | Cómo entra |
|---|---|---|
| Pregunta o promesa inicial | Solo la persona y texto | El encuadre se acerca en la frase clave y regresa |
| Algo que se puede mostrar | `toma` en franja 4:3 con barras negras | La primera con `cierre`; las siguientes con `corte` |
| Una frase dictada o escrita a una IA | `chat` | `circulo` |
| «Mis dibujos», «mis fotos», «mis clientes» | `cuadricula` | Líneas, cuadros uno por uno, salen igual |
| «Mi marca», «diseñar», «mi negocio» | `marca` | El logo se traza en el pecho y las tarjetas rodean la cabeza |
| «Editar», «mis videos» | `editor` | Su toma se aleja hasta quedar dentro, se borra un clip y regresa |

## Texto
- Frases de 2 a 6 palabras, en 1 a 3 renglones. Renglones pegados: el de abajo recorta al de arriba.
- Letra delgada para lo que conecta y `*gruesa` para lo que importa: una o dos por frase.
- `~encendida` (halo de color) solo en la palabra más emotiva; máximo dos o tres en todo el hook.
- `"modo": "cambia"` muestra una palabra a la vez en el mismo lugar; sirve sobre clips.
- Cambia de zona entre frases, sin tapar la cara. Con el chat abierto, usa `arriba`.
- La frase se va cuando empieza la siguiente o un poco antes del corte.

## Transiciones
- **Acercamiento**: solo en un corte de voz o al decir la frase clave. En `zoom`, 1.07 a 1.12.
- **`cierre`**: en 0.36 s las barras cierran la imagen a franja; la silueta de la persona se queda 2 instantes y destella en blanco sobre la toma nueva. Sin `silueta` destella la franja completa. Que la primera palabra caiga 0.16 s después del corte o más: antes, el destello blanco la tapa.
- **`circulo`**: la escena nueva se abre desde el centro en 0.32 s.
- **`corte`**: la toma entra un poco más cerca y frena.

## Duraciones que respiran
Tomas 0.8–1.5 s · chat 4–5 s · cuadrícula 1.8 s o más · marca 1.7 s o más · editor 2 s o más. Si duran más, la pantalla se queda quieta en medio; si duran menos, todo se acelera y `revisa` avisa.

## Silueta para el `cierre`
1. Saca el cuadro: `hook.py cuadro config.json --t 3.07 --salida antes.png` (un cuadro antes de que entre la toma).
2. Quítale el fondo con la herramienta que ya use la persona y guárdalo como PNG transparente del mismo tamaño (también sirve blanco sobre negro).
3. Ponlo en `"silueta": "antes_sin_fondo.png"`.
