# Bitácora de calidad y velocidad de reels

Nota de video del crítico (sobre 10) y tiempo por reel. Desde 2026-12-08 el crítico es objetivo (lista de control):
las notas anteriores no son comparables 1 a 1, pero muestran el techo de la rúbrica subjetiva.

| Fecha | Tanda | Config | Notas | Tiempo por reel | Qué cambió |
|---|---|---|---|---|---|
| 2026-12-04 | inicial | FreeLLMAPI, crítico subjetivo | 1,8 – 3,8 | ~531–698 s | punto de partida |
| 2026-12-07 | tanda2–5 | FreeLLMAPI / Opus, crítico subjetivo | 5,5 – 6,0 (techo) | ~360–480 s | render en paralelo, barreras de textos y cifras |
| 2026-12-08 | tanda6 | Opus guion, escenas FreeLLMAPI, crítico objetivo | 9,12 · 8,82 | 297 · 263 s | crítico objetivo; voz de respaldo con Gemini TTS |
| 2026-12-08 | tanda7 | ídem + validador de plantillas repetidas | 7,94 · 9,41 | 669 · 351 s | escenas gratis no respetan ≤3 s → reintentos |
| 2026-12-08 | tanda8 | **Opus guion + escenas** | **9,41 · 10,0** | **278 · 317 s** | elegido para la tanda semanal (≈ USD 0,5/reel de límite) |
| 2026-12-08 | tanda9 | Opus guion + escenas, topes celdas 32 / ticket 28 | **9,12 · 9,71** | **327 · 284 s** | sin reintentos por largo; ≈ USD 0,35/reel |

Siguiente: la falla más repetida era `legible@0.3` (3 de 4 reels): el gancho entraba palabra por palabra y a 0,3 s
estaba a medias. Desde 2026-12-08 la escena 0 arranca completa en el cuadro 0 (escena.html, `frame`). GGNarrator apagado
(clave borrada en AI Studio): la voz sale con Gemini TTS directo.
