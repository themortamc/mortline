"""Consistencia del crítico visual: puntúa el mismo reel N veces. Uso: uv run python bench/juez.py <carpeta_reel> [N]"""
import json, sys, tempfile
from pathlib import Path
from mortline import config, critica
cfg = config.cargar("mortups")
r = Path(sys.argv[1]); n = int(sys.argv[2]) if len(sys.argv) > 2 else 3
reel = next(r.glob("*.mp4"))
trab = next(p for p in Path("data/trabajo").iterdir() if (p / "guion.json").exists()
            and json.loads((p / "guion.json").read_text()).get("carpeta_final") == r.name)
datos = json.loads((trab / "guion.json").read_text())
notas = []
for _ in range(n):
    c = critica.video(cfg, reel, datos, Path(tempfile.mkdtemp()))
    notas.append(c["puntaje"] if c else None); print(notas[-1], (c or {}).get("veredicto", "")[:110], flush=True)
print("notas:", notas)
