"""Los formatos con más vistas reales salen más seguido, sin repetir los últimos. uso: uv run python tests/test_formato.py"""
import json
import random
import tempfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from mortline import guion

with tempfile.TemporaryDirectory() as d:
    cfg, hist = SimpleNamespace(datos=Path(d), perfil={}), SimpleNamespace(reels=[{"formato": "pregunta"}])
    random.seed(1)
    assert all(guion.elegir_formato(cfg, hist) != "pregunta" for _ in range(300)), "sin datos repitió un formato reciente"
    (Path(d) / "vistas_formato.json").write_text(json.dumps({"formatos": {"top3-errores": 400, "paradoja": 10, "pregunta": 900}}))
    c = Counter(guion.elegir_formato(cfg, hist) for _ in range(4000))
    assert c["pregunta"] == 0, "repitió un formato reciente aunque rinda"
    assert c["top3-errores"] > 1.5 * c["paradoja"] > 0, c
    (Path(d) / "vistas_formato.json").write_text("{roto")
    assert guion.elegir_formato(cfg, hist) in guion.FORMATOS
    print("ok", c.most_common(3))

# 2026-12-23: los reels de anuncios cerraban con "pedí la demo"; un anuncio no tiene demo.
from mortline import config as _c, guion as _g
_cfg = _c.cargar("mortups")
class _H: reels = [1, 2, 3]
assert _g.elegir_cta(_cfg, _H(), "anuncios") == "anuncios"
assert "demo" not in " ".join(v for k, v in _g.ctas(_cfg)["anuncios"].items() if k != "voz").lower()
assert _g.elegir_cta(_cfg, _H(), "catalogo") == _cfg.perfil["rotacion_ctas"][1] == _g.elegir_cta(_cfg, _H())
print("llamado de anuncios OK")
