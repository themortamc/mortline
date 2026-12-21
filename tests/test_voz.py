"""Verifica que la palabra en pantalla salte cuando la voz la dice (sube, sin agrandarse: agrandarla pegaba palabras) y no antes."""
import json, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
from mortline import animado, config
if __name__ == "__main__":
    cfg = config.cargar("mortups")
    esc = [{"plantilla": "titular", "textos": ["Cerrás la caja"], "icono": "sparkles", "resaltar": ["caja"], "ini": 0, "fin": 3}]
    placa = {"ini": 3, "llamado": "x", "web": "y", "logo": "", "precio": "", "voz": [[0.2, "Cerrás"], [1.0, "la"], [1.5, "caja"]]}
    with sync_playwright() as p:
        nav, pag = animado._abrir(p, cfg.assets, Path(tempfile.mkdtemp()), esc, placa, "editorial")
        def esc_de(t):
            pag.evaluate("t => frame(t)", t)
            return pag.evaluate("() => [...document.querySelectorAll('.escena .pal')].map(e => [e.textContent, e.style.translate, e.style.scale])")
        antes, durante = {k: v for k, v, _ in esc_de(1.2)}, {k: (v, s) for k, v, s in esc_de(1.66)}
        nav.close()
    assert antes.get("caja") in ("", None), antes
    sube, escala = durante["caja"]
    assert float(sube.split()[1].rstrip("px")) < -5 and escala in ("", None), durante
    print("voz sincronizada OK", antes, durante)
# GGNarrator lee lento (2,5 palabras/s, 2026-12-21): _a_ritmo lo lleva al rango del reel sin pasarse del 15 %.
import subprocess as _sp, tempfile as _tf
from mortline import voz
from pathlib import Path as _P
with _tf.TemporaryDirectory() as _d:
    _w = _P(_d) / "v.wav"
    _sp.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=d=20", str(_w)], check=True)
    _n = voz._a_ritmo(_w, "palabra " * 50, 20.0)  # 2,5 p/s
    assert abs(_n - 20 / 1.15) < 0.01 and 2.8 <= 50 / _n <= 3.0, _n
    assert voz._a_ritmo(_w, "palabra " * 60, 20.0) == 20.0  # 3 p/s: no se toca
print("ritmo OK")
