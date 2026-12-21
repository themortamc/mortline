"""Locución: GGNarrator (si hay GGNARRATOR_URL) o Gemini TTS directo con la clave de Google AI Studio."""

from __future__ import annotations

import base64
import subprocess
import time
import wave
from pathlib import Path

import requests

from .config import Config
from .llm import clave_gemini


class VozError(RuntimeError):
    pass


def _ggnarrator(cfg: Config, texto: str, estilo: str, voz: str) -> tuple[bytes, float]:
    r = requests.post(f"{cfg.ggnarrator_url}/api/tts/generate",
                      json={"text": texto, "style": estilo, "voiceName": voz, "autoProsody": True}, timeout=240)
    if r.status_code != 200:
        return r.status_code, r.text
    datos = r.json()
    return base64.b64decode(datos["audioBase64"]), float(datos.get("durationSeconds") or 0)


def _gemini(cfg: Config, texto: str, estilo: str, voz: str):
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{cfg.tts_modelo}:generateContent",
        headers={"x-goog-api-key": clave_gemini(cfg)},
        json={"contents": [{"parts": [{"text": f"{estilo}\nLeé este texto tal cual, sin agregar nada:\n\n{texto}"}]}],
              "generationConfig": {"responseModalities": ["AUDIO"],
                                   "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voz}}}}},
        timeout=240)
    if r.status_code != 200:
        return r.status_code, r.text
    pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    return pcm, 0.0


def _a_wav(pcm: bytes, destino: Path) -> float:
    """Gemini devuelve PCM 16 bits mono a 24 kHz sin cabecera."""
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return len(pcm) / 48000


ULTIMO = ""  # proveedor con el que salió la última voz


def generar(cfg: Config, texto: str, destino: Path, voz: str | None = None) -> float:
    if not cfg.ggnarrator_url and not cfg.gemini_key:
        raise VozError("Falta con qué grabar la voz: poné GEMINI_API_KEY (Google AI Studio) o GGNARRATOR_URL en el .env.")
    estilo = cfg.perfil.get("voz_estilo", "Narrador natural y cercano, ritmo ágil de reel, nada de locutor de radio.")
    usa_gg = bool(cfg.ggnarrator_url)
    nombre = "GGNarrator" if usa_gg else "Gemini TTS"
    ultimo = ""
    for intento in range(6):
        try:
            res = (_ggnarrator if usa_gg else _gemini)(cfg, texto, estilo, voz or cfg.voz)
            if isinstance(res[0], bytes):
                global ULTIMO
                ULTIMO = nombre  # el crítico exige GGNarrator: Gemini TTS directo suena robótico
                if usa_gg:
                    destino.write_bytes(res[0])
                    return _a_ritmo(destino, texto, res[1])
                return _a_ritmo(destino, texto, _a_wav(res[0], destino))
            codigo, cuerpo = res
            ultimo = f"HTTP {codigo}: {cuerpo[:300]}"
            if codigo == 429 and not usa_gg and len(cfg.gemini_keys) > 1 and intento < len(cfg.gemini_keys) - 1:
                clave_gemini(cfg, rotar=True)  # otra clave con cupo: sin esperar
                print(f"   {nombre} sin cupo en esta clave; pruebo con la siguiente…", flush=True)
                continue
            if codigo == 429:
                # Límite de Gemini TTS: esperar y reintentar (20 s, 40 s, 60 s...).
                print(f"   {nombre} está al límite de pedidos; espero {20 * (intento + 1)} s…", flush=True)
                time.sleep(20 * (intento + 1))
                continue
            if codigo in (400, 401, 403, 404) and usa_gg and cfg.gemini_keys:
                # GGNarrator con su clave vencida (pasó 2026-12-08): misma voz con Gemini TTS directo.
                print(f"   GGNarrator falló ({codigo}); grabo con Gemini TTS directo…", flush=True)
                usa_gg, nombre = False, "Gemini TTS"
                continue
            if codigo in (400, 401, 403, 404):
                break  # clave o modelo inválidos: reintentar no sirve
        except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
            ultimo = str(exc)
        time.sleep(5 * (intento + 1))
    raise VozError(f"{nombre} falló: {ultimo}")


RITMO_MIN, RITMO_OBJETIVO, ACELERAR_MAX = 2.8, 2.95, 1.15


def _a_ritmo(wav: Path, texto: str, dur: float) -> float:
    """GGNarrator con prosodia lee a ~2,5 palabras/s y el reel pide 2,6-3,8: se acelera hasta 15 % sin cambiar el tono."""
    pps = len(texto.split()) / dur if dur else 0
    if not pps or pps >= RITMO_MIN:
        return dur
    f = min(ACELERAR_MAX, RITMO_OBJETIVO / pps)
    tmp = wav.with_name(wav.stem + "_ritmo.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-nostdin", "-i", str(wav), "-af", f"atempo={f:.4f}", str(tmp)],
                   check=True, timeout=120)
    tmp.replace(wav)
    return dur / f


def proveedor(cfg: Config) -> str:
    return "GGNarrator" if cfg.ggnarrator_url else "Gemini TTS"
