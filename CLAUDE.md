# mortline
Pipeline de reels para cualquier marca/temática (Python 3.11+, uv, ffmpeg). Comando: `mortline`. Paquete en `mortline/`.
- Perfiles en `perfiles/<nombre>/` (`brief.md` + `perfil.toml`: temas, ángulos, CTAs, web, logo, voz, hashtags). Nada de
  mortups en el código ni en los prompts: va al brief/perfil. Sin rutas fijas de esta PC (defaults dentro del repo; las mías en `.env`).
- Proveedores: FreeLLMAPI si hay clave (la mía), si no Gemini con `GEMINI_API_KEY` (endpoint OpenAI-compatible);
  voz: GGNarrator si hay `GGNARRATOR_URL`, si no Gemini TTS directo (`voz.py`); si GGNarrator falla por clave (4xx), cae solo
  a Gemini TTS con las claves locales (pasó 2026-12-08: clave vencida en Cloud Run).
- Pruebas: `for t in tests/test_*.py; do uv run python $t; done` + `uv run python -m mortline.critica` (el hook Stop solo compila). Para verificar de verdad, generar un reel y mirar cuadros (ffmpeg -> PNG).
- En esta PC: FreeLLMAPI (app de escritorio, puerto 31416; abrir con `freellmapi-app`), voz GGNarrator LOCAL (`ggnarrator.service` de systemd --user,
  ~/repos/GGNarrator en http://127.0.0.1:31417, clave en ~/.config/ggnarrator.env; forzado a 127.0.0.1 con ~/.local/share/ggnarrator/solo-local.mjs). Sin claves en el repo.
- Estilo por defecto `animado`: `animado.py` + `animado/escena.html` (Playwright/Chromium, cuadro a cuadro) y `escenas.py`
  (JSON de escenas del LLM, validación, fallback). `--estilo stock` usa clips libres como antes.
- Al tocar `escena.html`: medir texto solo con el elemento ya en el DOM y visible (si no, mide 0); zona de contenido y 1420 px
  de subtítulos no se pisan (contenido entre y=450 y y=1250 y x=50..950, subtítulos en y=1420, zona segura: no usar los últimos ~380 px ni los 120 px de la derecha).
- Estilos visuales en `temas.py` (variables CSS + movimiento + subtítulos ASS) y su fondo/tratamiento en `escena.html` (`FONDOS`, bloques `body.t-<estilo>`).
  Formatos narrativos en `guion.FORMATOS` (+ `formatos_extra` del perfil) (estructura + escenas sugeridas). Ambos rotan sin repetir los últimos 4 (`historial.json`: `estilo_visual`, `formato`).
- Reels CORTOS desde 2026-12-15: voz mínima 15 s, guion de 48–64 palabras (~19 s). Motivo: datos de TikTok Studio, la gente se va a los
  3–7 s y casi nadie veía el final de los de 35–45 s (detalle en ~/brain/Investigaciones/2026-12-15 Reels que conviertan.md).
- Venta, no solo prolijidad: el gancho nombra el rubro; plantilla `demo` (catálogo en el celular -> pedido armado al WhatsApp,
  3 a 6 s) obligatoria en ángulos `escenas.ANGULOS_DEMO`; pastilla con el llamado (`pastilla` en [ctas] del perfil) solo en los últimos ~3 s antes de la placa (2026-12-21: desde el segundo 2 vendía antes de contar el problema);
  crítico con `para_quien`, `se_imagina` y `producto_visible`. Formatos se eligen por retención de TikTok
  (`publicar/tiktok_retencion.py` -> `data/retencion_formato.json`, local) antes que por vistas de YouTube.
- Carpetas: final `MORTLINE_SALIDA/<Título>/` (por defecto `reels/`; en esta PC `~/Downloads/job/reels`) (mp4, caption, portada); trabajo `data/trabajo/<fecha>_<slug>/` (guion, voz, créditos; `--rehacer` lo busca por título).
- Violeta de marca solo en la placa final; fuentes OFL en `assets/fonts/`. Para ver los estilos sin generar un reel: `animado.cuadros(...)`.
- Estilo `palitos`: muñeco de palitos SVG dibujado por código en `FONDOS.palitos` (poses interpoladas por escena según la plantilla, ocupa y=84..414; el contenido arranca en y>=450). Fuente Permanent Marker (Apache 2.0). Idea tomada de what-if-animation (MIT); no se copió código.
- Crítico (`critica.py`), objetivo desde 2026-12-08: lista de control, nota = % de chequeos que pasan × 10 (todo bien = 10).
  Guion: `chequeos_guion` (código: gancho ≤14 palabras y sin saludo, frases ≤22, sin frases de IA, largo) + `PREGUNTAS_GUION`
  (el modelo responde solo true/false). Video: `chequeos_escenas` (código: gancho titular, escenas ≤4 s, sin plantilla repetida
  seguida, ≥4 plantillas) + `PREGUNTAS_CUADRO` por cuadro (legible / ilustra lo que se dice en ese segundo / lleno), Gemini
  devuelve los segundos que fallan. Umbral 9 (guion y video), hasta 2 re-renders, siempre gana la mejor ronda. Nunca volver a
  una rúbrica de gusto (1-10 subjetivo): nunca daba 10 y el plateau era ~5. `--sin-critica` lo apaga. Guarda `critica_*` en guion.json.
- Objetos 3D: Fluent Emoji 3D (MIT) por nombre Unicode en inglés (`objetos3d.py`, índice `animado/emoji3d.json`, caché
  `data/cache/emoji3d/`); campo `objeto` en cualquier escena y plantilla `objeto`. Cámara 3D virtual en `frame()` de escena.html
  (entrada rotateY, push-in, roll, kick en `dato`/`mito`, flash tras el gancho, paralaje). SFX sintetizados en `sfx.py`.

- Calidad automática: `escenas._problemas` exige (2 primeros intentos) textos ≤ `MAX_CHARS`, cifras que estén en el guion/brief
  escenas ≤ 3 s (si no, `_partir` deja fragmentos sueltos) y nunca la misma plantilla dos veces seguidas; si el modelo
  no pone titular en la escena 0, `_validar_esquema` lo fuerza. Reel con crítica < `critica.NOTA_MINIMA` (6) se borra y se hace otro
  (hasta 2 veces). Prueba: `uv run python tests/test_escenas.py`.
- Mejora continua (pedido del dueño): cada vez que uses o pruebes el pipeline, ajustalo y pusheá. Registro: `data/criticas.jsonl`
  (cada crítica de video). Antes de tocar algo, contá qué arreglo se repite ahí y convertilo en una barrera en `escenas._problemas`
  (validación + prueba en tests/test_escenas.py), no solo en el prompt. 2026-12-04: lo más repetido era íconos genéricos (26/66),
  después textos cortados (15) y chicos (12) → barreras de largo, cifras, ≤3 s y objeto ≤2 veces.
- Formatos por vistas reales: `data/vistas_formato.json` (mediana por formato; en esta PC lo arma `publicar/yt_vistas.py`, local y sin
  subir) → `guion.elegir_formato` elige más los que rinden, con piso del 25 % para seguir probando. Tanda en esta PC:
  `publicar/semanal.sh` SOLO a pedido del dueño (timer `mortline-semanal.timer` deshabilitado 2026-12-21; no reactivarlo).
- Modelos (medido 2026-12-08, crítico objetivo): escenas con FreeLLMAPI 7,9–9,4 y 263–669 s (no respeta ≤3 s → reintentos y rondas);
  con Opus (`MORTLINE_OPUS=guion,escenas`) 9,4 y 10 en 278–317 s, ≈ USD 0,5 de límite del plan por reel. La tanda semanal usa Opus en
  guion y escenas (`publicar/semanal.sh`, local). Topes celdas 32 / ticket 28 medidos a ojo en neon y planilla (más se ve mal).
- Bitácora de pruebas: `bench/tanda*.txt` (salida con tiempos) y `bench/RESULTADOS.md` (resumen por tanda).
- El gancho (escena 0) se dibuja ya completo desde el cuadro 0 (`frame`: lt + 1,2 s); el primer cuadro es lo que ve la gente al pasar.
- Crítico de video: además del VLM, chequeos medidos del render (`critica.chequeos_render`: pegadas, zona segura, LUFS, velocidad de voz). Detalle en bench/RESULTADOS.md.
- Producto real (2026-12-21, el dueño vio un reel "confuso, así no vende"): en los ángulos de `[producto_real]` del perfil
  (mortups: `planillas`) es obligatoria la escena `producto` (4 a 7 s) con la captura REAL de `[capturas]` (tema -> slug o hoja puntual
  `slug-2`; PNG de productos-mortups/capturas.py). La captura va a todo el ancho y baja hasta los totales. Una tabla `celdas` inventada
  no cuenta: el crítico exige `producto_real`. Mientras hay un `titular` en pantalla no hay subtítulos (dos textos competían).
  Guion: el crítico exige `le_habla` (segunda persona, nunca la historia de un tercero) y `que_hace` (qué cargás y qué te muestra).
  Voz: `voz.ULTIMO` queda en `guion.json` como `voz_proveedor`; el crítico exige GGNarrator (`voz_natural`). NOTA_MINIMA subió a 8.
