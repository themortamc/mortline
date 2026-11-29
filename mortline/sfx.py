"""Efectos de sonido sintetizados (sin samples ni licencias): whoosh en cada corte, golpe en los impactos,
destello después del gancho y campanita en la placa final. Idea tomada de claude-animated-shorts (MIT);
la síntesis es propia y mínima (numpy)."""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 48000


def _ruido(dur: float, semilla: int) -> np.ndarray:
    return np.random.default_rng(semilla).standard_normal(int(dur * SR))


def _pasabajos(x: np.ndarray, corte: np.ndarray) -> np.ndarray:
    """Filtro de un polo con frecuencia de corte variable (Hz por muestra)."""
    a = 1 - np.exp(-2 * np.pi * corte / SR)
    y, acc = np.empty_like(x), 0.0
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def whoosh(semilla: int, dur: float = 0.32) -> np.ndarray:
    n = int(dur * SR)
    t = np.linspace(0, 1, n)
    corte = 300 + 4200 * np.sin(np.pi * t) ** 2          # el filtro abre y cierra: "fsshh"
    x = _pasabajos(_ruido(dur, semilla), corte)
    x -= _pasabajos(x, np.full(n, 180.0))               # saca el retumbe grave
    return x * np.sin(np.pi * t) ** 1.5


def golpe(semilla: int, dur: float = 0.22) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    f = 150 * np.exp(-t * 18) + 48                       # caída de tono tipo bombo
    cuerpo = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14)
    click = _ruido(dur, semilla) * np.exp(-t * 160) * 0.5
    return cuerpo + click


def destello(semilla: int) -> np.ndarray:
    x = whoosh(semilla, 0.5)[::-1]                        # whoosh invertido: sube hacia el corte
    return x


def campana(dur: float = 0.9) -> np.ndarray:
    t = np.arange(int(dur * SR)) / SR
    return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d)
               for f, a, d in ((1318.5, 1, 5), (1975.5, .45, 7), (2637, .25, 9))) * np.minimum(1, t * 400)


def pista(eventos: list[tuple[float, str]], total: float, destino: Path) -> Path:
    """eventos: [(segundo, tipo)] con tipo en corte|golpe|destello|placa. Escribe un WAV mono de `total` s."""
    buf = np.zeros(int(total * SR) + SR)
    vol = {"corte": .22, "golpe": .5, "destello": .3, "placa": .28}
    for i, (seg, tipo) in enumerate(eventos):
        x = {"corte": lambda: whoosh(i), "golpe": lambda: golpe(i), "destello": lambda: destello(i),
             "placa": campana}[tipo]()
        x = x / (np.abs(x).max() or 1) * vol[tipo]
        # el whoosh y el destello terminan justo en el corte; el resto arranca en el instante
        ini = int((seg - (len(x) / SR * .55 if tipo in ("corte", "destello") else 0)) * SR)
        ini = max(0, ini)
        fin = min(len(buf), ini + len(x))
        buf[ini:fin] += x[:fin - ini]
    buf = np.clip(buf[:int(total * SR)], -1, 1)
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((buf * 32767).astype("<i2").tobytes())
    return destino


if __name__ == "__main__":  # autochequeo: largo exacto y sin saturar
    import tempfile

    p = pista([(0.5, "corte"), (1.0, "golpe"), (1.2, "destello"), (2.0, "placa")], 3.0,
              Path(tempfile.gettempdir()) / "sfx_prueba.wav")
    with wave.open(str(p)) as w:
        assert w.getnframes() == 3 * SR
    print("ok", p)
