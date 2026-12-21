"""Configuración: se lee de .env (en la raíz del repo) y de variables de entorno."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key.strip(), value)


@dataclass(frozen=True)
class Config:
    llm_url: str
    llm_key: str
    llm_model: str
    llm_modelos: tuple[str, ...]
    llm_proveedor: str  # "freellmapi" o "gemini"
    gemini_key: str
    gemini_keys: tuple[str, ...]
    tts_modelo: str
    ggnarrator_url: str
    voz: str
    pixabay_key: str
    pexels_key: str
    web: str
    salida: Path
    whisper_modelo: str
    marca: Path
    perfil: dict
    logo: Path | None
    musica: Path
    datos: Path
    assets: Path
    productos: Path
    capturas: Path


def _clave(nombre: str) -> str:
    """Ignora valores de relleno tipo 'tu_clave' o 'xxx'."""
    v = os.environ.get(nombre, "").strip()
    if len(v) < 16 or v.lower() in {"tu_clave", "your_key", "changeme"} or set(v) <= {"x", "X"}:
        return ""
    return v


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


def perfiles() -> list[str]:
    return sorted(p.parent.name for p in (ROOT / "perfiles").glob("*/perfil.toml"))


def _perfil(nombre: str) -> dict:
    import tomllib

    carpeta = ROOT / "perfiles" / nombre
    if not (carpeta / "perfil.toml").exists():
        raise SystemExit(f"No existe el perfil «{nombre}». Perfiles: {', '.join(perfiles())}. "
                         "Para uno nuevo copiá perfiles/ejemplo a perfiles/<nombre> y editalo.")
    p = tomllib.loads((carpeta / "perfil.toml").read_text(encoding="utf-8"))
    p["nombre"] = nombre
    p["carpeta"] = carpeta
    if not p.get("temas") or not p.get("angulos") or not p.get("ctas"):
        raise SystemExit(f"perfiles/{nombre}/perfil.toml necesita [temas], [angulos] y [ctas.<nombre>].")
    p.setdefault("rotacion_ctas", list(p["ctas"]))
    return p


def cargar(perfil: str | None = None) -> Config:
    _load_dotenv(ROOT / ".env")
    perfil = perfil or os.environ.get("MORTLINE_PERFIL", "mortups")
    p = _perfil(perfil)
    key = os.environ.get("FREELLMAPI_KEY", "")
    key_file = Path(os.environ.get("FREELLMAPI_KEY_FILE", "~/.freellmapi-key")).expanduser()
    if not key and key_file.exists():
        key = key_file.read_text(encoding="utf-8").strip()
    # Se pueden poner varias claves separadas por coma: cuando una se queda sin cupo (429) se pasa a la siguiente.
    gemini_keys = tuple(k.strip() for k in (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").split(",")
                        if len(k.strip()) >= 16)
    gemini = gemini_keys[0] if gemini_keys else ""
    # Cada usuario pone su propia clave: FreeLLMAPI (si está) o Google AI Studio. MORTLINE_LLM fuerza uno.
    proveedor = os.environ.get("MORTLINE_LLM", "").lower() or ("freellmapi" if key or not gemini else "gemini")
    if proveedor == "gemini":
        url, key, modelos_def = GEMINI_URL, gemini, "gemini-flash-latest,gemini-flash-lite-latest"
    else:
        url = os.environ.get("FREELLMAPI_URL", "http://127.0.0.1:31416/v1")
        modelos_def = "auto:guiones,auto:smartest,auto"
    datos = ROOT / "data"
    return Config(
        llm_url=url.rstrip("/"),
        llm_key=key,
        llm_model=os.environ.get("MORTLINE_MODELO", "auto"),
        # Para escribir se prueban primero modelos fuertes; si no responden, se pasa al siguiente.
        llm_modelos=tuple(m.strip() for m in os.environ.get(
            "MORTLINE_MODELOS", modelos_def).split(",") if m.strip()),
        llm_proveedor=proveedor,
        gemini_key=gemini,
        gemini_keys=gemini_keys,
        tts_modelo=os.environ.get("MORTLINE_TTS_MODELO", "gemini-3.8-flash-tts"),  # el de GGNarrator; el 2.5 preview sonaba robótico (2026-12-21)
        ggnarrator_url=os.environ.get("GGNARRATOR_URL", "").strip().rstrip("/"),
        voz=os.environ.get("MORTLINE_VOZ", "Puck"),
        pixabay_key=_clave("PIXABAY_API_KEY"),
        pexels_key=_clave("PEXELS_API_KEY"),
        web=p.get("web", ""),
        salida=Path(os.environ.get("MORTLINE_SALIDA", str(ROOT / "reels"))).expanduser()
        / ("" if perfil == "mortups" else perfil),
        whisper_modelo=os.environ.get("MORTLINE_WHISPER", "small"),
        marca=p["carpeta"] / "brief.md",
        perfil=p,
        logo=(p["carpeta"] / p["logo"]) if p.get("logo") and (p["carpeta"] / p["logo"]).exists() else None,
        musica=ROOT / "music",
        datos=datos,
        assets=ROOT / "assets",
        productos=Path(os.environ.get("MORTLINE_PRODUCTOS", str(ROOT / "productos.json"))).expanduser(),
        capturas=Path(os.environ.get("MORTLINE_CAPTURAS", str(ROOT / "capturas"))).expanduser(),
    )
