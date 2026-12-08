"""Crítico exigente: puntúa guion y video contra lo que hacen los reels/shorts virales y devuelve arreglos.

Rúbrica basada en: lo medido en 20 shorts animados virales (claude-animated-shorts, references/STYLE_BIBLE.md)
y las señales de ranking de Reels/TikTok/Shorts (retención del primer segundo, % visto, envíos, rewatch).
"""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path

import requests

from . import llm
from .config import GEMINI_URL, Config

UMBRAL_GUION = 8.5
UMBRAL_VIDEO = 8.0
NOTA_MINIMA = 4.5  # debajo de esto el reel se descarta y se hace otro con tema nuevo (hasta 2 veces)

RUBRICA_GUION = """Sos el editor más exigente de un canal de shorts con millones de vistas. Puntuás de 1 a 10 sin regalar
nada: 9-10 = está al nivel de los shorts más virales del mundo; 7 = correcto pero olvidable; 5 = la gente swipea.
Criterios (cada uno 1-10):
- gancho: la primera frase se entiende en 1 segundo y obliga a quedarse (paradoja, dato absurdo pero real,
  algo que le pasa al espectador). Nada de "Hola", "Hoy te cuento", ni preguntas genéricas.
- tension: cada frase abre una pregunta nueva o sube la apuesta; hay escalada y un giro; no hay relleno ni frases
  que valgan para cualquier tema.
- claridad: una sola idea central, explicada con algo concreto o una analogía cotidiana; se entiende sin conocer el tema.
- remate: el final paga lo que prometió el gancho, con una vuelta corta o irónica; el llamado es uno solo y breve.
- voz: suena hablado y natural para la audiencia del brief (no leído, no publicitario, sin frases de IA).
- compartible: alguien lo mandaría a un amigo o lo guardaría.
- fidelidad: respeta el brief y el pedido (no inventa datos, cifras ni testimonios).
"puntaje" = promedio. "arreglos": 2 a 5 cambios concretos y accionables (qué frase, qué poner en su lugar).
Respondé SOLO JSON: {"criterios": {"gancho": n, ...}, "puntaje": n, "veredicto": "una línea", "arreglos": ["..."]}"""

RUBRICA_VIDEO = """Sos director de edición de un canal de shorts animados con millones de vistas (nivel Kurzgesagt,
Zack D. Films, Johnny Harris en vertical). Te paso cuadros de un reel vertical en orden (con su segundo) y el guion.
Puntuás de 1 a 10 sin regalar nada (9-10 = indistinguible de un short viral profesional).
Criterios (cada uno 1-10):
- gancho_visual: el primer cuadro frena el scroll (texto grande, contraste, una idea).
- legibilidad: todo el texto se lee en un celular, nada cortado, tapado ni encimado con los subtítulos.
- ilustra: cada cuadro muestra literalmente lo que se dice en ese momento (no decoración genérica).
- variedad: cambia la composición entre cortes; no parece la misma plantilla repetida.
- acabado: jerarquía, alineación, márgenes y colores de nivel profesional.
- edicion: ritmo de cortes y movimiento (se nota cámara/entradas), cierre limpio.
"puntaje" = promedio. "arreglos": 2 a 5 cambios concretos para las ESCENAS (qué segundo, qué plantilla o texto
usar en su lugar; textos más cortos; qué ilustrar). No pidas cambios de voz ni de guion.
Respondé SOLO JSON: {"criterios": {"gancho_visual": n, ...}, "puntaje": n, "veredicto": "una línea", "arreglos": ["..."]}"""


def _puntaje(d: dict) -> float:
    try:
        return float(d.get("puntaje") or sum(d["criterios"].values()) / len(d["criterios"]))
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return 0.0


def guion(cfg: Config, datos: dict, brief: str, pedido: str) -> dict:
    texto = "\n".join(f"{i + 1}. {e['texto']}" for i, e in enumerate(datos["escenas"]))
    d = llm.chat_json(cfg, RUBRICA_GUION + "\n\nBrief:\n" + brief,
                      f"Pedido: {pedido}\nTítulo en pantalla: {datos.get('titulo', '')}\n\nGuion:\n{texto}", temperature=0.2)
    d["puntaje"] = round(_puntaje(d), 2)
    return d


def elegir_tiempos(asentados: list[float], n: int = 10) -> list[float]:
    """0,3 s (el primer cuadro, el que frena el scroll) + n-1 escenas ya asentadas, repartidas a lo largo del reel.
    Así el crítico no ve palabras a medio entrar y no pide arreglar textos 'cortados' que no lo están."""
    resto = sorted(asentados)
    if len(resto) > n - 1:
        resto = [resto[round(k * (len(resto) - 1) / (n - 2))] for k in range(n - 1)]
    return [0.3] + [round(t, 1) for t in resto]


assert elegir_tiempos([float(i) for i in range(1, 21)]) == [0.3, 1.0, 3.0, 6.0, 8.0, 11.0, 13.0, 15.0, 18.0, 20.0]
assert elegir_tiempos([2.0, 5.5]) == [0.3, 2.0, 5.5]


def _tira(reel: Path, destino: Path, n: int = 10, asentados: list[float] | None = None) -> tuple[Path, list[float]]:
    """Hoja de cuadros en una sola imagen: con `asentados` (segundo en que cada escena ya entró) mira esos;
    si no, n cuadros repartidos (el primero en 0,3 s)."""
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(reel)],
                               capture_output=True, text=True).stdout or 0)
    tiempos = (elegir_tiempos([t for t in asentados if t < dur - 0.2], n) if asentados else
               [0.3] + [round(0.3 + (dur - 1.5) * k / (n - 1), 1) for k in range(1, n)])
    n = len(tiempos)
    cuadros = []
    for k, t in enumerate(tiempos):
        c = destino.parent / f"c{k:02}.jpg"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(reel), "-frames:v", "1",
                        "-vf", f"scale=432:-1,drawtext=text='{t:.1f}s':x=8:y=8:fontsize=26:fontcolor=white:box=1:boxcolor=black",
                        str(c)], check=True)
        cuadros.append(c)
    entradas = [x for c in cuadros for x in ("-i", str(c))]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *entradas, "-filter_complex",
                    "".join(f"[{i}]" for i in range(n)) + f"xstack=inputs={n}:grid=5x{(n + 4) // 5}:fill=black", str(destino)], check=True)
    for c in cuadros:
        c.unlink()
    return destino, tiempos


def video(cfg: Config, reel: Path, datos: dict, trabajo: Path, asentados: list[float] | None = None) -> dict | None:
    """Un modelo con visión mira una hoja de cuadros del reel: primero el proveedor de texto (FreeLLMAPI elige
    un modelo con visión), y Gemini directo de respaldo. Si ninguno responde, devuelve None."""
    if not cfg.llm_key and not cfg.gemini_keys:
        return None
    tira, tiempos = _tira(reel, trabajo / "tira.jpg", asentados=asentados)
    b64 = base64.b64encode(tira.read_bytes()).decode()
    guion_txt = " ".join(e["texto"] for e in datos["escenas"])
    usuario = [{"type": "text", "text": f"Cuadros (izq→der, arriba→abajo) en los segundos {tiempos}.\nGuion: {guion_txt}"},
               {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}]
    ultimo = ""
    # Gemini primero: juez fijo y parejo. FreeLLMAPI rota modelos y al mismo reel le daba 3,5 y 5,5 (2026-12-08).
    intentos = [(GEMINI_URL, lambda: llm.clave_gemini(cfg), m)
                for _ in cfg.gemini_keys for m in ("gemini-flash-latest", "gemini-flash-lite-latest")]
    if cfg.llm_proveedor == "freellmapi" and cfg.llm_key:
        intentos += [(cfg.llm_url, lambda: cfg.llm_key, m) for m in (*cfg.llm_modelos, "auto")]
    for url, clave, modelo in intentos:
        try:
            r = requests.post(f"{url}/chat/completions",
                              headers={"Authorization": f"Bearer {clave()}"},
                              json={"model": modelo, "temperature": 0.2,
                                    "messages": [{"role": "system", "content": RUBRICA_VIDEO},
                                                 {"role": "user", "content": usuario}]}, timeout=180)
            if r.status_code == 200:
                d = llm.extraer_json(r.json()["choices"][0]["message"]["content"] or "")
                if d:
                    d["puntaje"] = round(_puntaje(d), 2)
                    return d
            if r.status_code == 429 and url == GEMINI_URL:
                llm.clave_gemini(cfg, rotar=True)
            ultimo = f"HTTP {r.status_code}: {r.text[:150]}"
        except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
            ultimo = str(exc)
    print(f"   (crítico visual no respondió: {ultimo})")
    return None


def mostrar(nombre: str, d: dict) -> None:
    crit = " · ".join(f"{k} {v}" for k, v in (d.get("criterios") or {}).items())
    print(f"   🧐 {nombre}: {d['puntaje']}/10 — {d.get('veredicto', '')}\n      {crit}")
    for a in (d.get("arreglos") or [])[:5]:
        print(f"      - {a}")


if __name__ == "__main__":  # autochequeo del promedio
    assert _puntaje({"criterios": {"a": 8, "b": 9}}) == 8.5
    assert _puntaje({"puntaje": "7.5"}) == 7.5
    assert _puntaje({}) == 0.0
    print("ok", json.dumps(RUBRICA_GUION[:20]))
