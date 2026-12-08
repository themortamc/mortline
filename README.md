<div align="center">

# 🎬 mortline

### Escribís una idea. Sale un reel listo para subir.

Guion, voz, animación con objetos 3D, cámara, subtítulos, sonido y caption, en **un solo comando**.<br>
Un **crítico con IA** mira cada reel y lo rehace hasta que esté a la altura de los shorts virales.<br>
Corre en tu PC y alcanza con **una clave gratis de Google AI Studio**.

![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-guion%20%2B%20voz-4285F4?logo=googlegemini&logoColor=white)
![ffmpeg](https://img.shields.io/badge/ffmpeg-libass-007808?logo=ffmpeg&logoColor=white)
![Costo por reel](https://img.shields.io/badge/costo%20por%20reel-%240-22c55e)
![Formato](https://img.shields.io/badge/1080×1920-Reels%20·%20TikTok%20·%20Shorts-111)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

<img src="assets/demo.jpg" alt="Cuadros de reels generados por mortline: objetos 3D que flotan, textos animados en distintos estilos visuales y subtítulos palabra por palabra" width="100%">

</div>

```console
$ mortline --perfil libre "La historia real del gran incendio de Londres de 1666 y por qué murieron tan pocas personas"
● [1/6] Escribiendo el guion con FreeLLMAPI…
   🧐 guion (ronda 1): …/10 — el crítico reescribe hasta llegar a 9 o se queda con la mejor versión
● [2/6] Grabando la voz con GGNarrator (Puck)…
● [3/6] Sincronizando subtítulos palabra por palabra (Whisper)…
● [4/6] Diseñando las escenas animadas con FreeLLMAPI…
● [5/6] Armando el video (cortes, placa final, música, subtítulos)…
   🧐 video (ronda 1): 8.24/10 — falla: sin_repetir, legible@0.3, ilustra@10.9
   🧐 video (ronda 2): 9.12/10 — falla: sin_repetir, legible@18.1
   Me quedo con la versión de 9.12/10
● [6/6] Guardando caption, créditos e historial…
✅ Listo en 297 s · 44.5 s de reel
```

> Salida real (2026-12-08). El crítico es una lista de control objetiva: cada falla dice qué chequeo y en qué segundo, y la nota es el % de chequeos que pasan × 10, así que un reel sin fallas saca 10.


---

## ✨ Qué lo hace distinto

| | |
|---|---|
| 🗣️ **Pedido en texto libre** | `mortline "lo que quieras"`. La IA elige sola el formato narrativo que mejor le sirve a tu idea. |
| 🧐 **Crítico objetivo** | Lista de control, no gusto. Guion: gancho corto y sin saludo, frases cortas, sin frases de IA, largo justo (lo mide el código) y gancho concreto, una idea, ejemplo, remate, un solo llamado y nada inventado (el modelo responde sí/no). Video: gancho titular, escenas ≤ 4 s, sin plantilla repetida, variedad (código) y, cuadro por cuadro, texto legible, ilustra lo que se dice y no está vacío (Gemini mira los cuadros). Nota = % que pasa × 10. Si no llega a 9, lo rehace con las fallas concretas. **Siempre se queda con la mejor versión.** |
| 🧊 **Objetos 3D** | Más de 1.600 objetos 3D ([Fluent Emoji 3D](https://github.com/microsoft/fluentui-emoji), MIT) que entran girando, flotan y tienen sombra. Cada escena muestra lo que se está diciendo. |
| 🎥 **Cámara 3D virtual** | Las escenas entran girando en perspectiva, la cámara empuja sin parar, se inclina, se sacude en los impactos, hay un destello después del gancho y el fondo se mueve con paralaje. Son reglas medidas en shorts virales. |
| 🔊 **Sonido sintetizado** | Whoosh en cada corte, golpe en los impactos y campanita en el cierre, generados por código (sin samples ni licencias). Mezcla a -14 LUFS. |
| 🎨 **9 estilos visuales** | `cuaderno`, `pizarra`, `editorial`, `ticket`, `planilla`, `neon`, `pop`, `minimal` y `palitos` (con un muñeco que actúa). Rotan solos. |
| 🧭 **9 formatos narrativos** | `paradoja`, `mito-verdad`, `problema-solucion`, `top3-errores`, `antes-despues`, `tutorial-3-pasos`, `dato-sorprendente`, `pregunta` y `cliente-tipo`, o los tuyos. |
| 🏷️ **Perfiles** | Una carpeta por marca o canal: qué se puede decir, el tono, los temas, los llamados, el logo y los hashtags. |
| 💸 **$0 por reel** | Gemini gratis (podés cargar varias claves y rota sola cuando una se queda sin cupo), Whisper local, ffmpeg y Chromium. |

## 🚀 Empezar en 2 minutos

Necesitás [uv](https://docs.astral.sh/uv/), `ffmpeg` (con libass) y una clave gratis de
[Google AI Studio](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/themortamc/mortline.git && cd mortline
uv sync
uv run playwright install chromium        # el navegador que dibuja las animaciones
cp .env.example .env                      # pegá tu GEMINI_API_KEY
uv run mortline --perfil libre "la historia más rara que conozcas"
```

El reel queda en `reels/<Título>/` con el `.mp4` (1080×1920, H.264 + AAC), el `caption.txt` con hashtags y una `portada.jpg` para la grilla.

> Probado en Linux. En macOS debería andar igual; en Windows usá `uv run mortline` (no está probado).

<details>
<summary><b>¿Preferís FreeLLMAPI o tu propio TTS?</b></summary>

- **Guion**: con `FREELLMAPI_URL` + `FREELLMAPI_KEY` en el `.env` usa tu instancia de [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) en lugar de Gemini (`MORTLINE_LLM=gemini` fuerza Gemini).
- **Voz**: con `GGNARRATOR_URL` usa tu deploy de [GGNarrator](https://github.com/themortamc/GGNarrator); si no, Gemini TTS. Si GGNarrator responde con error de clave, sigue solo con Gemini TTS.
- **Varias claves de Gemini**: `GEMINI_API_KEY=clave1,clave2,clave3`. Cuando una devuelve 429 pasa a la siguiente.
- **El crítico visual** usa siempre Gemini (tiene que *ver* los cuadros), así que necesita `GEMINI_API_KEY`.
</details>

## 🕹️ Uso

```bash
mortline "por qué el cielo es azul, tono gracioso"   # pedido libre
mortline                                  # sin pedido: elige solo un tema nuevo del perfil
mortline --perfil recetas                 # otra marca o canal (carpeta perfiles/recetas)
mortline --cantidad 5                     # tanda de 5 reels distintos
mortline --formato paradoja --estilo-visual neon
mortline --voz Kore                       # cualquier voz de Gemini: Puck, Kore, Charon, Fenrir, Zephyr, Leda, Aoede…
mortline --sin-critica                    # más rápido, sin rondas de calidad
mortline --sin-musica --sin-sfx
mortline --estilo stock                   # clips de bancos libres en vez de animación
mortline --rehacer "Título del reel"      # rehace la animación con la misma voz y guion
mortline historial                        # lo que ya se hizo (no repite temas ni ganchos)
```

## 🧠 Cómo funciona

```mermaid
flowchart LR
    P[💬 Pedido libre<br/>o tema del perfil] --> G[✍️ Guion<br/>Gemini]
    G --> CG{🧐 Crítico<br/>de guion}
    CG -- "< 8,5: reescribe" --> G
    CG -- ok --> V[🎙️ Voz<br/>Gemini TTS]
    V --> W[⏱️ Tiempos por palabra<br/>faster-whisper]
    W --> E[🎨 Escenas<br/>plantillas + objetos 3D]
    E --> R[🎬 Render cuadro a cuadro<br/>Chromium + ffmpeg]
    R --> CV{🧐 Crítico<br/>de video}
    CV -- "< 8: rehace escenas" --> E
    CV -- "gana la mejor ronda" --> F[📱 mp4 + caption + portada]
```

1. **Guion**: el modelo escribe con el brief del perfil y un formato narrativo. Pasa un editor (largo, voz, datos) y después el crítico.
2. **Voz y tiempos**: Gemini TTS graba la locución y Whisper (local) marca cuándo se dice cada palabra.
3. **Escenas**: el modelo diseña los cortes (`desde` = número de palabra), la plantilla, los textos y el objeto 3D de cada escena. Se valida y ningún plano dura más de 3 s.
4. **Render**: [`escena.html`](mortline/animado/escena.html) se dibuja cuadro a cuadro en Chromium headless con `frame(t)`, así el resultado es determinista. ffmpeg suma los subtítulos, la voz, la música y los efectos.
5. **Crítica visual**: Gemini mira una hoja con 10 cuadros del reel, lo puntúa y pide arreglos concretos. Hay hasta 2 rondas más y se queda la mejor.

## 🏷️ Tu propia marca o canal

```bash
cp -r perfiles/ejemplo perfiles/micanal
$EDITOR perfiles/micanal/brief.md perfiles/micanal/perfil.toml
mortline --perfil micanal                 # o MORTLINE_PERFIL=micanal en el .env
```

| Archivo | Qué va |
|---|---|
| `brief.md` | Quién habla, a quién, qué se puede decir y qué no, idioma y tono. Lo respetan el guion, el editor, el crítico y las escenas. |
| `perfil.toml` | `[temas]` × `[angulos]` (rotan sin repetir), `[ctas.*]` (voz, botón de la placa y cierre del caption), `web`, `logo`, `voz_estilo`, `estilo`, hashtags y, si querés, `formatos`, `estilos_visuales` y `[formatos_extra.*]` propios. |

Vienen tres perfiles: [`libre`](perfiles/libre) para pedidos sueltos, [`ejemplo`](perfiles/ejemplo) con un canal de ciencia
y [`mortups`](perfiles/mortups), una marca real que vende (fue el origen del proyecto).

## 🎨 Plantillas

| Plantilla | Qué muestra |
|---|---|
| `objeto` | objeto 3D grande que entra girando y flota, con 1 o 2 líneas |
| `titular` | texto grande que entra palabra por palabra, con objeto 3D o ícono |
| `pasos` | lista numerada de 2 o 3 pasos |
| `flujo` | cajas unidas por flechas (causa → efecto) |
| `dato` | número grande que sube, con sacudón y golpe de sonido |
| `chat` | celular con una conversación |
| `grafico` | barras que crecen |
| `mito` | el mito tachado y la verdad abajo |
| `antes_despues` | panel partido: antes apagado, ahora encendido |
| `ticket` | ticket térmico que se imprime |
| `celdas` | planilla con celdas que se llenan |

Para sumar una: una función en `PLANTILLAS` de [`escena.html`](mortline/animado/escena.html) y su nombre en
[`escenas.PLANTILLAS`](mortline/escenas.py). Los estilos visuales viven en [`temas.py`](mortline/temas.py).

## 📈 Pensado para el algoritmo

- **El gancho en el primer segundo**: la voz arranca sin silencio y el primer cuadro ya tiene texto y objeto.
- **Nunca un cuadro quieto**: corte o movimiento cada menos de 3 s, con la cámara empujando siempre.
- **Mínimo 30 s** de voz: si el guion queda corto se reescribe; nunca se rellena con silencio.
- **Subtítulos quemados** palabra por palabra (mucha gente mira sin sonido).
- **Un solo llamado** por reel y caption con palabras que se buscan y una invitación a mandárselo a alguien (los envíos pesan mucho).
- **Variedad automática** de tema, formato, estilo, gancho y música, porque las plataformas castigan lo repetitivo.

## 🗂️ Qué se guarda dónde

| Qué | Dónde |
|---|---|
| Reels terminados | `reels/` (o `MORTLINE_SALIDA`), una carpeta por título |
| Guion, voz, críticas y créditos de cada reel | `data/trabajo/<fecha>_<tema>/` (lo usa `--rehacer`) |
| Historial para no repetir | `data/historial-<perfil>.json` |
| Objetos 3D y modelo de Whisper | `data/cache/` y `modelos/` (se bajan solos la primera vez) |
| Claves | `.env` (nunca va a git) |

## 🙏 Créditos y licencias

- Código: MIT.
- Objetos 3D: [Fluent Emoji](https://github.com/microsoft/fluentui-emoji) de Microsoft (MIT), bajados desde jsDelivr.
- Íconos: [Lucide](https://lucide.dev) (ISC, en `mortline/animado/iconos/`).
- Fórmula de guion y reglas de cámara inspiradas en *claude-animated-shorts* de Mr omi (MIT). No se copió código.
- Fuentes (SIL OFL / Apache 2.0, en `assets/fonts/`): Hanken Grotesk, Poppins, DM Serif Display, Bungee, Lilita One, Caveat Brush, Patrick Hand, Gaegu, Courier Prime, Space Mono y Permanent Marker.
- Clips y música: de bancos libres; cada reel guarda sus fuentes en `creditos.txt`.
- Logo de mortups (`perfiles/mortups/logo.jpg`): marca de su dueño, no está incluida en la licencia MIT.
