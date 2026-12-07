# mortline
Pipeline de reels para cualquier marca/temática (Python 3.11+, uv, ffmpeg). Comando: `mortline`. Paquete en `mortline/`.
- Perfiles en `perfiles/<nombre>/` (`brief.md` + `perfil.toml`: temas, ángulos, CTAs, web, logo, voz, hashtags). Nada de
  mortups en el código ni en los prompts: va al brief/perfil. Sin rutas fijas de esta PC (defaults dentro del repo; las mías en `.env`).
- Proveedores: FreeLLMAPI si hay clave (la mía), si no Gemini con `GEMINI_API_KEY` (endpoint OpenAI-compatible);
  voz: GGNarrator si hay `GGNARRATOR_URL`, si no Gemini TTS directo (`voz.py`).
- Pruebas: `uv run python tests/test_escenas.py` y `tests/test_formato.py` (el hook Stop solo compila). Para verificar de verdad, generar un reel y mirar cuadros (ffmpeg -> PNG).
- En esta PC: FreeLLMAPI (app de escritorio, puerto 31416; abrir con `freellmapi-app`), voz GGNarrator. Sin claves en el repo.
- Estilo por defecto `animado`: `animado.py` + `animado/escena.html` (Playwright/Chromium, cuadro a cuadro) y `escenas.py`
  (JSON de escenas del LLM, validación, fallback). `--estilo stock` usa clips libres como antes.
- Al tocar `escena.html`: medir texto solo con el elemento ya en el DOM y visible (si no, mide 0); zona de contenido y 1420 px
  de subtítulos no se pisan (contenido entre y=450 y y=1250 y x=50..950, subtítulos en y=1420, zona segura: no usar los últimos ~380 px ni los 120 px de la derecha).
- Estilos visuales en `temas.py` (variables CSS + movimiento + subtítulos ASS) y su fondo/tratamiento en `escena.html` (`FONDOS`, bloques `body.t-<estilo>`).
  Formatos narrativos en `guion.FORMATOS` (+ `formatos_extra` del perfil) (estructura + escenas sugeridas). Ambos rotan sin repetir los últimos 4 (`historial.json`: `estilo_visual`, `formato`).
- Voz mínima 30 s (GGNarrator ~3,2 palabras/s; guion de 100–120 palabras); si no llega se reescribe el guion hasta 2 veces y si no, error.
- Carpetas: final `MORTLINE_SALIDA/<Título>/` (por defecto `reels/`; en esta PC `~/Downloads/job/reels`) (mp4, caption, portada); trabajo `data/trabajo/<fecha>_<slug>/` (guion, voz, créditos; `--rehacer` lo busca por título).
- Violeta de marca solo en la placa final; fuentes OFL en `assets/fonts/`. Para ver los estilos sin generar un reel: `animado.cuadros(...)`.
- Estilo `palitos`: muñeco de palitos SVG dibujado por código en `FONDOS.palitos` (poses interpoladas por escena según la plantilla, ocupa y=84..414; el contenido arranca en y>=450). Fuente Permanent Marker (Apache 2.0). Idea tomada de what-if-animation (MIT); no se copió código.
- Crítico (`critica.py`): guion (texto, umbral 8,5, hasta 3 reescrituras) y video (Gemini mira una hoja de 10 cuadros,
  umbral 8, hasta 2 re-renders de escenas). Siempre gana la mejor ronda. `--sin-critica` lo apaga. Guarda `critica_*` en guion.json.
- Objetos 3D: Fluent Emoji 3D (MIT) por nombre Unicode en inglés (`objetos3d.py`, índice `animado/emoji3d.json`, caché
  `data/cache/emoji3d/`); campo `objeto` en cualquier escena y plantilla `objeto`. Cámara 3D virtual en `frame()` de escena.html
  (entrada rotateY, push-in, roll, kick en `dato`/`mito`, flash tras el gancho, paralaje). SFX sintetizados en `sfx.py`.

- Calidad automática: `escenas._problemas` exige (2 primeros intentos) textos ≤ `MAX_CHARS`, cifras que estén en el guion/brief
  y escenas ≤ 3 s (si no, `_partir` deja fragmentos sueltos). Reel con crítica < `critica.NOTA_MINIMA` (4,5) se borra y se hace otro
  (hasta 2 veces). Prueba: `uv run python tests/test_escenas.py`.
- Mejora continua (pedido del dueño): cada vez que uses o pruebes el pipeline, ajustalo y pusheá. Registro: `data/criticas.jsonl`
  (cada crítica de video). Antes de tocar algo, contá qué arreglo se repite ahí y convertilo en una barrera en `escenas._problemas`
  (validación + prueba en tests/test_escenas.py), no solo en el prompt. 2026-12-04: lo más repetido era íconos genéricos (26/66),
  después textos cortados (15) y chicos (12) → barreras de largo, cifras, ≤3 s y objeto ≤2 veces.
- Formatos por vistas reales: `data/vistas_formato.json` (mediana por formato; en esta PC lo arma `publicar/yt_vistas.py`, local y sin
  subir) → `guion.elegir_formato` elige más los que rinden, con piso del 25 % para seguir probando. Tanda semanal en esta PC:
  `publicar/semanal.sh` + temporizador `mortline-semanal.timer` (domingos 10 h; log en `publicar/semanal.log`).
