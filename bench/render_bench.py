"""Mide el render animado: cuadros/seg secuencial (como hoy). Uso: uv run python bench/render_bench.py"""
import json, time, sys, tempfile
from pathlib import Path
from mortline import animado, config
if __name__ == "__main__":  # spawn reimporta este archivo en cada proceso
    cfg = config.cargar("mortups")
    d = json.load(open(sorted(Path("data/trabajo").glob("2026-12-07_0134*"))[0] / "guion.json"))
    vis = d["visuales"]; seg = float(sys.argv[1]) if len(sys.argv) > 1 else 6.0
    paso = 35 / len(vis)
    lista = [{**v, "ini": i * paso, "fin": (i + 1) * paso} for i, v in enumerate(vis)]
    placa = {"ini": 35.0, "llamado": "Pedí tu demo", "web": cfg.web, "logo": str(cfg.logo or ""), "precio": ""}
    tmp = Path(tempfile.mkdtemp())
    t = time.time()
    animado.renderizar(lista, placa, seg, cfg.assets, tmp, tmp / "m.mp4", estilo="editorial")
    dt = time.time() - t
    print(f"{seg*30:.0f} cuadros en {dt:.1f} s → {seg*30/dt:.1f} cuadros/s · reel de 40 s ≈ {40*30/(seg*30/dt):.0f} s por render")

    # Comparación: mismo render en 1 tramo vs en paralelo; cuadros iguales (PSNR alto) y misma cantidad.
    if "--comparar" in sys.argv:
        import os, subprocess
        os.environ["MORTLINE_RENDER_HILOS"] = "1"; t = time.time()
        animado.renderizar(lista, placa, seg, cfg.assets, tmp, tmp / "uno.mp4", estilo="editorial"); t1 = time.time() - t
        os.environ.pop("MORTLINE_RENDER_HILOS"); t = time.time()
        animado.renderizar(lista, placa, seg, cfg.assets, tmp, tmp / "par.mp4", estilo="editorial"); t2 = time.time() - t
        cnt = lambda f: subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                                        "stream=nb_read_frames", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip()
        ps = subprocess.run(["ffmpeg", "-i", str(tmp / "uno.mp4"), "-i", str(tmp / "par.mp4"), "-lavfi", "psnr", "-f", "null", "-"],
                            capture_output=True, text=True).stderr.split("PSNR")[-1][:120]
        print(f"1 tramo {t1:.1f} s · {animado.hilos()} tramos {t2:.1f} s · cuadros {cnt(tmp/'uno.mp4')} vs {cnt(tmp/'par.mp4')}")
        print(ps)
        assert cnt(tmp / "uno.mp4") == cnt(tmp / "par.mp4")
