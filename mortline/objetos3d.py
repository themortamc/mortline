"""Objetos 3D para ilustrar escenas: Fluent Emoji 3D de Microsoft (licencia MIT, ~1600 objetos renderizados en 3D).
No son imágenes generadas con IA. Se bajan solos la primera vez (CDN jsDelivr) y quedan en data/cache/emoji3d/."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

import requests

AQUI = Path(__file__).resolve().parent
CDN = "https://cdn.jsdelivr.net/gh/microsoft/fluentui-emoji@main/assets/"
# Sinónimos útiles que no son nombres de emoji (el LLM suele pedirlos así).
SINONIMOS = {"phone": "mobile phone", "cellphone": "mobile phone", "smartphone": "mobile phone", "celular": "mobile phone",
             "money": "money bag", "cash": "dollar banknote", "earth": "globe showing americas", "world": "globe showing americas",
             "planet": "ringed planet", "idea": "light bulb", "time": "alarm clock", "clock": "alarm clock",
             "chart": "chart increasing", "growth": "chart increasing", "store": "convenience store", "shop": "convenience store",
             "shopping": "shopping cart", "cart": "shopping cart", "computer": "laptop", "message": "speech balloon",
             "chat": "speech balloon", "question": "red question mark", "warning": "warning", "error": "cross mark",
             "ok": "check mark button", "check": "check mark button", "tools": "hammer and wrench", "tool": "wrench",
             "fire": "fire", "rocket": "rocket", "brain": "brain", "heart": "red heart", "car": "automobile",
             "food": "hamburger", "doctor": "stethoscope", "health": "stethoscope", "list": "clipboard", "sheet": "spiral notepad",
             "box": "package", "order": "package", "delivery": "delivery truck", "eye": "eyes", "star": "glowing star",
             "sun": "sun", "light": "light bulb", "science": "test tube", "dna": "dna", "bacteria": "microbe"}


@lru_cache(maxsize=1)
def indice() -> dict[str, str]:
    return json.loads((AQUI / "animado" / "emoji3d.json").read_text(encoding="utf-8"))


def _tokens(t: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z0-9]+", t.lower()) if len(w) > 1}


def buscar(pedido: str) -> str | None:
    """Nombre del objeto 3D que mejor encaja con `pedido` (en inglés, 1-3 palabras), o None."""
    if not pedido or not pedido.strip():
        return None
    idx = indice()
    p = pedido.strip().lower()
    p = SINONIMOS.get(p, p)
    if p in idx:
        return p
    q = _tokens(p)
    if not q:
        return None
    mejor, nota = None, 0.0
    for nombre in idx:
        n = _tokens(nombre)
        comun = len(q & n)
        if not comun:
            continue
        s = comun / len(q) + 0.5 * comun / len(n)  # cubrir el pedido y no traer nombres largos de más
        if s > nota:
            mejor, nota = nombre, s
    return mejor if nota >= 0.8 else None  # mejor sin objeto que con uno equivocado


def archivo(nombre: str, cache: Path) -> Path | None:
    """PNG local del objeto (lo baja una vez). None si no se pudo."""
    ruta = indice().get(nombre)
    if not ruta:
        return None
    destino = cache / (re.sub(r"[^a-z0-9]+", "_", nombre) + ".png")
    if destino.exists() and destino.stat().st_size > 1000:
        return destino
    cache.mkdir(parents=True, exist_ok=True)
    try:
        r = requests.get(CDN + requests.utils.quote(ruta), timeout=30)
        if r.status_code == 200 and r.content[:4] == b"\x89PNG":
            destino.write_bytes(r.content)
            return destino
    except requests.RequestException:
        pass
    return None


def preparar(escenas: list[dict], cache: Path) -> None:
    """Para cada escena con "objeto", deja en "obj3d" la URI del PNG (o lo quita si no hay)."""
    for e in escenas:
        nombre = buscar(e.get("objeto") or "")
        png = archivo(nombre, cache) if nombre else None
        e["obj3d"] = png.as_uri() if png else ""


if __name__ == "__main__":  # autochequeo
    assert buscar("sun") == "sun"
    assert buscar("phone") == "mobile phone"
    assert buscar("money bag") == "money bag"
    assert buscar("hammer") is not None
    assert buscar("asdfgh") is None
    assert buscar("blue sky") is None
    print("ok", buscar("rocket"), buscar("planet earth"), buscar("light bulb"))
