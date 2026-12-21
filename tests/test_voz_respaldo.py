"""Si GGNarrator responde 401 (clave vencida), la voz sale por Gemini TTS directo."""
import tempfile
from pathlib import Path
from types import SimpleNamespace

from mortline import voz

llamadas = []
voz._ggnarrator = lambda *a: (llamadas.append("gg"), (401, "API key not valid"))[1]
voz._gemini = lambda *a: (llamadas.append("gemini"), (b"\0\0" * 24000,))[1]
voz.time.sleep = lambda s: None
cfg = SimpleNamespace(ggnarrator_url="https://x", gemini_key="k", gemini_keys=["k"], perfil={}, voz="Puck")
dur = voz.generar(cfg, "hola", Path(tempfile.mkdtemp()) / "v.wav")
assert llamadas == ["gg", "gemini"] and dur > 0, (llamadas, dur)
print("ok")
# 2026-12-21: el reel recuerda con qué salió la voz; si cayó a Gemini TTS, el crítico lo marca (sonaba robótica).
assert voz.ULTIMO == "Gemini TTS", voz.ULTIMO
from mortline import critica
assert critica.chequeos_voz({"voz_proveedor": voz.ULTIMO})[0] == {"voz_natural": False}
print("proveedor de voz registrado OK")
