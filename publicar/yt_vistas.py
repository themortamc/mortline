"""Vistas públicas de los Shorts del canal → mediana de vistas por formato en data/vistas_formato.json.
mortline la usa para elegir más seguido los formatos que rinden (guion.elegir_formato).
uso: uv run python publicar/yt_vistas.py"""
import datetime, json, re, statistics, urllib.request
from collections import defaultdict
from pathlib import Path

CANAL = "https://www.youtube.com/channel/UCBUY97B4RyMe9bpvFUqxt6Q/shorts?hl=en"
DATA = Path(__file__).resolve().parent.parent / "data"


def vistas(txt: str) -> int:
    """'484 views' → 484, '1.2K views' → 1200, 'No views' → 0."""
    m = re.match(r"([\d.]+)\s*([KM]?)", txt.replace(",", ""))
    return int(float(m.group(1)) * {"": 1, "K": 1e3, "M": 1e6}[m.group(2)]) if m else 0


def shorts() -> list[tuple[str, int]]:
    # shortcut: lee solo la primera página del canal (~48 shorts); con más, seguir el token de continuación.
    req = urllib.request.Request(CANAL, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en-US,en;q=0.9"})
    html = urllib.request.urlopen(req, timeout=30).read().decode()
    data = json.loads(re.search(r"var ytInitialData = (\{.*?\});</script>", html).group(1))
    out = []

    def walk(x):
        if isinstance(x, dict):
            if "shortsLockupViewModel" in x:
                o = x["shortsLockupViewModel"].get("overlayMetadata", {})
                # YouTube movió las vistas de secondaryText a secondRow.metadataParts (dic 2026): leer ambos
                txt = o.get("secondaryText", {}).get("content") or " ".join(
                    p.get("text", {}).get("content", "") for p in o.get("secondRow", {}).get("metadataParts", []))
                out.append((o.get("primaryText", {}).get("content", ""), vistas(txt)))
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(data)
    return out


def limpio(t: str) -> str:
    return re.sub(r"#\S+", "", t).strip().lower()


def main():
    lista = shorts()
    assert lista, "YouTube no devolvió shorts (¿cambió la página?)"
    assert any(v for _, v in lista), "todas las vistas en 0: YouTube cambió el formato; no piso vistas_formato.json"
    hist = json.loads((DATA / "historial.json").read_text())
    reels = hist["reels"] if isinstance(hist, dict) else hist
    formato = {limpio(r["titulo"]): r.get("formato") for r in reels if r.get("titulo") and r.get("formato")}
    por = defaultdict(list)
    for titulo, v in lista:
        t = limpio(titulo)
        f = formato.get(t) or next((f for k, f in formato.items() if t.startswith(k) or k.startswith(t)), None)
        if f:
            por[f].append(v)
    medianas = {f: statistics.median(v) for f, v in por.items()}
    (DATA / "vistas_formato.json").write_text(json.dumps(
        {"fecha": datetime.date.today().isoformat(), "formatos": medianas, "n": {f: len(v) for f, v in por.items()}},
        ensure_ascii=False, indent=1) + "\n")
    total = sum(v for _, v in lista)
    print(f"{len(lista)} shorts, {total} vistas, mediana {statistics.median(v for _, v in lista):.0f}")
    for t, v in sorted(lista, key=lambda x: -x[1])[:5]:
        print(f"  {v:>6}  {limpio(t)[:60]}")
    for f, m in sorted(medianas.items(), key=lambda x: -x[1]):
        print(f"  formato {f}: mediana {m:.0f} ({len(por[f])} shorts)")


if __name__ == "__main__":
    main()
