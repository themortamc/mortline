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
