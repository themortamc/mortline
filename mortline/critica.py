"""Crítico exigente: puntúa guion y video contra lo que hacen los reels/shorts virales y devuelve arreglos.

Rúbrica basada en: lo medido en 20 shorts animados virales (claude-animated-shorts, references/STYLE_BIBLE.md)
y las señales de ranking de Reels/TikTok/Shorts (retención del primer segundo, % visto, envíos, rewatch).
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path

import requests

from . import llm
from .config import GEMINI_URL, Config

UMBRAL_GUION = 9.0   # notas objetivas: % de chequeos que pasan × 10; un reel sin fallas saca 10
UMBRAL_VIDEO = 9.0
NOTA_MINIMA = 6.0  # debajo de esto el reel se descarta y se hace otro con tema nuevo (hasta 2 veces)

# Lista de control, no gusto: cada ítem se cumple o no. Lo medible lo chequea el código; el modelo solo responde
# preguntas de sí/no que se pueden verificar leyendo el texto o mirando el cuadro.
PREGUNTAS_GUION = {
    "gancho_concreto": "¿La primera frase tiene una cifra, una contradicción o una situación concreta que vive el espectador?",
    "una_idea": "¿Todas las frases (menos el llamado final) tratan la misma idea central?",
    "ejemplo": "¿Hay al menos un ejemplo concreto o una comparación con algo cotidiano?",
    "sin_relleno": "¿Cada frase aporta algo nuevo (un dato, paso o consecuencia) y ninguna repite otra con otras palabras?",
    "remate": "¿La frase anterior al llamado responde o cierra lo que planteó la primera frase?",
    "un_llamado": "¿Hay exactamente un llamado a la acción y está en la última frase?",
    "fiel": "¿Todas las cifras, nombres y testimonios están en el brief o el pedido, o son de conocimiento general?",
    # Persuasión (2026-12-15): la gente se va a los 3–7 s; tiene que saber al toque si le habla a él y qué gana.
    "para_quien": "¿En las primeras 6 palabras del guion (o en el título) se nombra el rubro o a quién le habla?",
    "se_imagina": "¿Se cuenta un momento concreto de uso (qué hace el cliente y qué le llega o qué deja de hacer el dueño) que se pueda imaginar, y no solo beneficios abstractos?",
}
RUBRICA_GUION = ("Revisás un guion de short con una lista de control. Respondé cada pregunta con true o false según se "
                 "cumpla literalmente; no opines de calidad ni de gusto.\n"
                 + "\n".join(f"- {k}: {q}" for k, q in PREGUNTAS_GUION.items())
                 + '\nPara cada false, un arreglo concreto (qué frase cambiar y por cuál).\n'
                 'Respondé SOLO JSON: {"checks": {"gancho_concreto": true, ...}, "arreglos": ["..."]}')

PREGUNTAS_CUADRO = {
    "legible": "todo el texto entra completo en el cuadro: no está cortado por un borde ni encimado con otro texto o con los subtítulos",
    "ilustra": "lo que se ve (objeto, número, palabra o ícono principal) corresponde a algo de lo que se dice en ese momento",
    "lleno": "hay un elemento principal claro que ocupa al menos un tercio del cuadro (no está casi vacío)",
}
RUBRICA_VIDEO = ("Revisás cuadros de un reel vertical (en orden, con su segundo arriba a la izquierda) con una lista de control. "
                 "Para cada cuadro chequeá:\n" + "\n".join(f"- {k}: {q}" for k, q in PREGUNTAS_CUADRO.items())
                 + "\nLos subtítulos de abajo no cuentan como texto cortado si se leen enteros. No opines de estilo ni de gusto.\n"
                 "Listá en cada clave los segundos de los cuadros que NO cumplen (lista vacía si todos cumplen) y un arreglo "
                 "concreto por falla para las ESCENAS (qué segundo, qué texto o plantilla poner). No pidas cambios de voz ni de guion.\n"
                 'Respondé SOLO JSON: {"fallas": {"legible": [], "ilustra": [], "lleno": []}, "arreglos": ["..."]}')

SALUDOS = re.compile(r"^(hola|buen[oa]s|hoy (te|les|vamos)|en este video|bienvenid)", re.I)
FRASES_IA = ("en el mundo de", "no es solo", "sumergite", "sumérgete", "descubrí cómo", "en resumen", "clave del éxito",
             "llevá tu negocio al siguiente nivel", "imaginá un mundo")


def _resultado(checks: dict[str, bool], arreglos: list[str]) -> dict:
    """Nota = % de chequeos que pasan × 10: objetiva y alcanzable (todo bien = 10)."""
    fallan = [k for k, v in checks.items() if not v]
    return {"criterios": {k: int(bool(v)) for k, v in checks.items()},
            "puntaje": round(10 * (len(checks) - len(fallan)) / max(1, len(checks)), 2),
            "veredicto": "falla: " + ", ".join(fallan) if fallan else "pasa todos los chequeos",
            "arreglos": arreglos}


def chequeos_guion(datos: dict) -> tuple[dict[str, bool], list[str]]:
    """Lo medible del guion, sin modelo."""
    from .guion import RANGO_PALABRAS, contar_palabras
    textos = [e["texto"] for e in datos["escenas"]]
    frases = [f for f in re.split(r"(?<=[.!?])\s+", " ".join(textos).replace("...", "…")) if f.strip()]  # "..." es pausa, no fin de frase
    primera = frases[0] if frases else ""
    n = contar_palabras(datos)
    largas = [f for f in frases if len(re.findall(r"\w+", f)) > 22]
    ia = [x for x in FRASES_IA if x in " ".join(textos).lower()]
    checks = {"gancho_corto": len(re.findall(r"\w+", primera)) <= 10,
              "gancho_sin_saludo": not SALUDOS.match(primera.strip(" ¿¡")),
              "frases_cortas": not largas,
              "sin_frases_ia": not ia,
              "ritmo_hablado": sum(2 <= len(re.findall(r"\w+", f)) <= 6 for f in frases) >= 2,
              "largo": RANGO_PALABRAS[0] - 6 <= n <= RANGO_PALABRAS[1] + 6}
    arreglos = ([f"La primera frase tiene más de 10 palabras (se tiene que decir en ~3 s): acortala a una idea («{primera}»)."] * (not checks["gancho_corto"])
                + ["Sacá el saludo o la introducción del arranque: empezá directo con el dato."] * (not checks["gancho_sin_saludo"])
                + [f"Partí esta frase en dos (más de 22 palabras): «{f}»" for f in largas[:2]]
                + [f"Sacá la frase hecha «{x}»." for x in ia]
                + ["Todas las frases tienen el mismo largo y suena a lectura: sumá al menos 2 frases de golpe de 2 a 6 palabras."]
                * (not checks["ritmo_hablado"])
                + [f"Tiene {n} palabras; tiene que quedar entre {RANGO_PALABRAS[0]} y {RANGO_PALABRAS[1]}."] * (not checks["largo"]))
    return checks, arreglos


def guion(cfg: Config, datos: dict, brief: str, pedido: str) -> dict:
    checks, arreglos = chequeos_guion(datos)
    texto = "\n".join(f"{i + 1}. {e['texto']}" for i, e in enumerate(datos["escenas"]))
    d = llm.chat_json(cfg, RUBRICA_GUION + "\n\nBrief:\n" + brief,
                      f"Pedido: {pedido}\nTítulo en pantalla: {datos.get('titulo', '')}\n\nGuion:\n{texto}", temperature=0)
    resp = d.get("checks") or {}
    checks.update({k: resp.get(k) is True for k in PREGUNTAS_GUION})
    return _resultado(checks, arreglos + [str(a) for a in d.get("arreglos") or []])


def chequeos_escenas(visuales: list[dict], tramos: list[tuple[float, float]], fin_voz: float) -> tuple[dict[str, bool], list[str]]:
    """Lo medible del armado visual, sin modelo: gancho, ritmo y variedad."""
    pl = [v["plantilla"] for v in visuales]
    largas = [round(a, 1) for (a, b), v in zip(tramos, visuales)
              if a < fin_voz - 0.4 and min(b, fin_voz) - a > (6.3 if v["plantilla"] == "demo" else 3.2)]
    repes = [round(tramos[i][0], 1) for i in range(1, len(pl)) if pl[i] == pl[i - 1]]
    checks = {"gancho_titular": bool(pl) and pl[0] == "titular",
              "ritmo": not largas,
              "sin_repetir": not repes,
              "variedad": len(set(pl)) >= min(4, len(pl)),
              # el producto se ve (demo, conversación, planilla o ticket), no solo frases y emojis
              "producto_visible": bool(set(pl) & {"demo", "chat", "celdas", "ticket"})}
    arreglos = (["La escena 0 tiene que ser «titular»."] * (not checks["gancho_titular"])
                + [f"La escena del segundo {t} dura más de 3 s: partila en dos." for t in largas]
                + [f"En el segundo {t} se repite la plantilla anterior: usá otra." for t in repes]
                + ["Usá al menos 4 plantillas distintas."] * (not checks["variedad"])
                + ["Mostrá el producto: sumá una escena «demo» (o «chat», «celdas» o «ticket»)."] * (not checks["producto_visible"]))
    return checks, arreglos


assert chequeos_escenas([{"plantilla": p} for p in ("titular", "lista", "objeto", "cifra")],
                        [(0, 2), (2, 4), (4, 6), (6, 8)], 8)[0] == {**dict.fromkeys(("gancho_titular", "ritmo", "sin_repetir", "variedad"), True), "producto_visible": False}
assert chequeos_escenas([{"plantilla": p} for p in ("titular", "demo", "objeto", "chat")], [(0, 2), (2, 7.5), (7.5, 9), (9, 11)], 11)[0]["ritmo"]
assert not chequeos_escenas([{"plantilla": "lista"}] * 2, [(0, 5), (5, 7)], 7)[0]["ritmo"]
assert _resultado({"a": True, "b": False}, [])["puntaje"] == 5.0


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


def video(cfg: Config, reel: Path, datos: dict, trabajo: Path, asentados: list[float] | None = None,
          escenas: tuple[list[dict], list[tuple[float, float]], float] | None = None, palabras: list | None = None,
          render: list | None = None) -> dict | None:
    """Un modelo con visión mira una hoja de cuadros del reel: primero el proveedor de texto (FreeLLMAPI elige
    un modelo con visión), y Gemini directo de respaldo. Si ninguno responde, devuelve None."""
    if not cfg.llm_key and not cfg.gemini_keys:
        return None
    tira, tiempos = _tira(reel, trabajo / "tira.jpg", asentados=asentados)
    b64 = base64.b64encode(tira.read_bytes()).decode()
    if palabras:  # lo que se dice alrededor de cada cuadro, para que "ilustra" se pueda verificar
        dicho = "\n".join(f"{t}s: " + " ".join(p.texto for p in palabras if t - 2.0 <= p.inicio <= t + 0.5) for t in tiempos)
    else:
        dicho = "Guion: " + " ".join(e["texto"] for e in datos["escenas"])
    usuario = [{"type": "text", "text": f"Cuadros (izq→der, arriba→abajo) en los segundos {tiempos}.\nLo que se dice:\n{dicho}"},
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
                if d and isinstance(d.get("fallas"), dict):
                    return _resultado_video(d, tiempos, escenas, chequeos_render(reel, render, palabras))
            if r.status_code == 429 and url == GEMINI_URL:
                llm.clave_gemini(cfg, rotar=True)
            ultimo = f"HTTP {r.status_code}: {r.text[:150]}"
        except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
            ultimo = str(exc)
    print(f"   (crítico visual no respondió: {ultimo})")
    return None


def sonoridad(reel: Path) -> tuple[float, float]:
    """Sonoridad integrada (LUFS) y pico real (dBTP) medidos con ffmpeg (EBU R128)."""
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(reel), "-af", "ebur128=peak=true",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    pk = re.findall(r"Peak:\s+(-?[\d.]+|-inf) dBFS", err)
    return (float(i[-1]) if i else -99.0), (float(pk[-1]) if pk and pk[-1] != "-inf" else -99.0)


def chequeos_render(reel: Path | None, render: list | None, palabras: list | None) -> tuple[dict[str, bool], list[str]]:
    """Medidas del reel terminado, sin modelo: texto sin palabras pegadas y dentro de la zona segura de IG/TikTok,
    voz desde el primer medio segundo y sonido en el estándar de las redes (-14 LUFS ±2, pico ≤ -1 dBTP)."""
    checks, arreglos = {}, []
    if render is not None:
        peg = [d for d in render if d[1] == "pegadas"]
        # el navegador avisa desde 40–965 × 150–1300 px; 12 px de tolerancia para brillos y bordes inclinados
        fuera = [d for d in render if d[1] != "pegadas" and len(d) >= 7
                 and (d[3] < 28 or d[4] > 977 or d[5] < 138 or d[6] > 1312)]
        checks |= {"sin_pegadas": not peg, "zona_segura": not fuera}
        arreglos += [f"En el segundo {t} las palabras «{par}» se ven pegadas: acortá ese texto." for t, _, par, *_ in peg[:2]]
        arreglos += [f"En el segundo {d[0]} «{str(d[2]).strip()[:25]}» se sale de la zona segura: acortá ese texto."
                     for d in fuera[:2]]
    if palabras:
        checks["voz_temprana"] = palabras[0].inicio <= 0.5
        vel = len(palabras) / max(1.0, palabras[-1].inicio)
        checks["velocidad_reel"] = 2.6 <= vel <= 3.8  # ritmo de short: más lento aburre y alarga el reel
        arreglos += [f"La voz va a {vel:.1f} palabras por segundo (tiene que ir entre 2,6 y 3,8)."] * (not checks["velocidad_reel"])
    if reel is not None and reel.exists():
        lufs, pico = sonoridad(reel)
        checks["sonido_estandar"] = -16.0 <= lufs <= -12.0 and pico <= -1.0
    return checks, arreglos


assert chequeos_render(None, [(1.5, "pegadas", "la lista", 3)], None)[0] == {"sin_pegadas": False, "zona_segura": True}
assert chequeos_render(None, [], None)[0] == {"sin_pegadas": True, "zona_segura": True}


def _resultado_video(d: dict, tiempos: list[float], escenas, medidas=({}, [])) -> dict:
    """Un chequeo por cuadro y pregunta (+ los del armado y las medidas): cada falla resta lo mismo."""
    checks, arreglos = chequeos_escenas(*escenas) if escenas else ({}, [])
    checks, arreglos = checks | medidas[0], arreglos + medidas[1]
    for k in PREGUNTAS_CUADRO:
        malos = _segundos(d["fallas"].get(k))
        checks.update({f"{k}@{t}": t not in malos for t in tiempos})
    r = _resultado(checks, arreglos + [str(a) for a in d.get("arreglos") or []])
    r["criterios"] = {k: v for k, v in r["criterios"].items() if "@" not in k} | {
        k: sum(r["criterios"][f"{k}@{t}"] for t in tiempos) for k in PREGUNTAS_CUADRO}
    return r


def _segundos(lista) -> set[float]:
    out = set()
    for t in lista or []:
        try:
            out.add(round(float(str(t).rstrip("s")), 1))
        except ValueError:
            pass
    return out


def mostrar(nombre: str, d: dict) -> None:
    crit = " · ".join(f"{k} {v}" for k, v in (d.get("criterios") or {}).items())
    print(f"   🧐 {nombre}: {d['puntaje']}/10 — {d.get('veredicto', '')}\n      {crit}")
    for a in (d.get("arreglos") or [])[:5]:
        print(f"      - {a}")


if __name__ == "__main__":  # autochequeo: un guion prolijo pasa todo lo medible; fallas por cuadro restan parejo
    bueno = {"escenas": [{"texto": "Tu almacén pierde plata cada vez que redondeás un precio. " + "Una frase corta de prueba acá. " * 3},
                         {"texto": "Probá anotar los precios exactos. " + "Una frase corta de prueba acá. " * 3 + "Seguinos para más."}]}
    assert all(chequeos_guion(bueno)[0].values()), chequeos_guion(bueno)
    assert not chequeos_guion({"escenas": [{"texto": "Hola, hoy te cuento algo."}]})[0]["gancho_sin_saludo"]
    r = _resultado_video({"fallas": {"legible": ["2.0s"], "ilustra": [], "lleno": []}}, [0.3, 2.0], None)
    assert r["puntaje"] == round(10 * 5 / 6, 2) and r["criterios"]["legible"] == 1, r
    print("ok")
