"""Escenas visuales del estilo animado: el LLM las diseña, se validan y se ajustan al tiempo de la voz."""

from __future__ import annotations

import collections
import json
import re

from . import animado, guion, llm
from .config import Config

PLANTILLAS = {
    # plantilla: (mínimo de textos, máximo de textos, icono por defecto)
    "titular": (1, 3, "sparkles"),   # texto grande con entrada por palabra + icono arriba
    "pasos": (2, 3, "list-checks"),  # lista numerada 1-2-3
    "flujo": (2, 3, "arrow-right"),  # cajas unidas por flechas (A -> B -> C), la última destacada
    "dato": (2, 2, "clock"),         # número grande que sube [valor, etiqueta]
    "chat": (2, 4, "message-circle"),  # celular con conversación (cliente / negocio)
    "grafico": (3, 5, "trending-up"),  # barras que crecen [título, etiqueta1..4]
    "mito": (2, 2, "x"),             # [mito tachado, verdad]
    "antes_despues": (2, 2, "check"),  # [cómo era antes, cómo es ahora]
    "ticket": (3, 5, "receipt"),     # [encabezado, renglón..., total] con "detalle | valor"
    "celdas": (2, 5, "file-spreadsheet"),  # filas de planilla "etiqueta | valor" que se llenan
    "objeto": (1, 2, "sparkles"),    # objeto 3D grande que flota y gira + 1 o 2 líneas cortas
    "demo": (2, 4, "store"),         # el producto en uso: catálogo en el celular -> pedido armado al WhatsApp del dueño
    "producto": (1, 2, "file-spreadsheet"),  # captura REAL del producto (la planilla de verdad) con zoom: [qué se ve, (dato clave)]
}
MAX_CHARS = {"objeto": 26, "titular": 28, "pasos": 26, "flujo": 22, "dato": 28, "chat": 34, "grafico": 22,
             "mito": 40, "antes_despues": 40, "ticket": 28, "celdas": 32, "demo": 24, "producto": 26}
ALIAS = {"titulo": "titular", "texto": "titular", "paso": "pasos", "dato": "dato", "datos": "dato", "numero": "dato",
         "número": "dato", "flujos": "flujo", "graficos": "grafico", "gráfico": "grafico", "barras": "grafico",
         "whatsapp": "chat", "conversacion": "chat", "antes-despues": "antes_despues", "antesdespues": "antes_despues",
         "antes/despues": "antes_despues", "mito_verdad": "mito", "mito-verdad": "mito", "recibo": "ticket",
         "planilla": "celdas", "celda": "celdas", "tabla": "celdas", "catalogo": "demo", "catálogo": "demo", "pedido": "demo"}
MAX_SEG = 2.9    # un corte como mucho cada ~3 s
MIN_SEG = 0.9
DEMO_SEG = (3.0, 6.0)  # la demo necesita tiempo para verse: catálogo, toques y el pedido que llega
PRODUCTO_SEG = (4.0, 7.0)  # la captura real necesita tiempo para leerse (2026-12-21: sin el producto real el reel no se entendía)
LARGAS = {"demo": DEMO_SEG, "producto": PRODUCTO_SEG}  # únicas escenas que pueden pasar los 3 s
# Escenas sin frase propia en pantalla: solo en estas van subtítulos. En el resto la escena ya dice la idea y los subtítulos
# en pedazos ("preventista y", "cargás lo que") competían con ella (2026-12-21, el dueño: "es confuso").
CON_SUBTITULOS = {"producto", "demo", "celdas", "ticket", "grafico"}
# Ángulos donde lo que se vende es el pedido por catálogo: ahí el reel tiene que mostrarlo funcionando (ver el producto en uso
# sube la intención de compra: Elder y Krishna 2012). Investigación 2026-12-15 en el brain.
ANGULOS_DEMO = {"catalogo", "demo", "menu-qr"}

PROMPT = """Sos director de motion graphics de reels verticales explicativos. Recibís el guion hablado con cada
palabra numerada y el segundo en que se dice, el FORMATO narrativo del reel y el ESTILO visual activo (paleta,
tipografía y fondo propios: las plantillas se adaptan solas). Diseñás los cortes visuales que acompañan a la voz.

Plantillas disponibles (campo "plantilla"):
- titular: texto grande. "textos": 1 a 3 líneas cortas (máx 28 caracteres c/u). "icono" obligatorio. Es la base del gancho y del remate.
- pasos: lista numerada. "textos": 2 o 3 pasos de máx 4 palabras. Para procesos ("elige, se arma, te llega") y tutoriales.
- flujo: cajas con flechas. "textos": 2 o 3 cajas de máx 3 palabras (ej. "Tu negocio", "Catálogo web", "Tu plata" o "Sol", "Luz", "8 minutos"). Opcional "iconos": un icono por caja. La última caja se destaca. Para transformaciones, causa -> efecto.
- dato: número grande. "textos": [valor, etiqueta]. El valor es corto ("24 a 72 hs", "30.000", "0 comisiones"), la etiqueta máx 5 palabras. SOLO con cifras que están en el brief o en el guion; jamás inventes números.
- chat: conversación de WhatsApp. "textos": 2 a 4 mensajes alternados (1.º cliente, 2.º el negocio, etc.), máx 6 palabras c/u.
- grafico: barras que suben. "textos": [título corto, etiqueta1, etiqueta2, (etiqueta3), (etiqueta4)], etiquetas de 1 o 2 palabras. Sin cifras ni porcentajes.
- mito: mito tachado y la verdad abajo. "textos": [el mito (máx 8 palabras), la verdad (máx 10 palabras)].
- antes_despues: panel partido. "textos": [cómo era antes (máx 8 palabras), cómo es ahora (máx 8 palabras)].
- ticket: ticket que se imprime. "textos": [encabezado corto, 1 a 3 renglones "detalle | valor", total "Total | valor"]. Sin precios reales inventados: usá cantidades o pedidos ("Pedido 1 | armado").
- objeto: un OBJETO 3D grande en el centro que flota y gira (lo que se nombra: el sol, un celular, una bolsa de plata). "textos": 1 o 2 líneas cortas (máx 26 caracteres). "objeto" obligatorio. Es la plantilla más visual: usala seguido cuando se nombra algo concreto (no en el gancho).
- demo: EL PRODUCTO FUNCIONANDO en un celular: catálogo del negocio, el cliente toca "+" en cada producto, toca "Pedir por WhatsApp" y al dueño le llega el pedido armado. "textos": [nombre del negocio genérico del rubro (máx 24 caracteres, ej. "Ferretería del barrio", "Rotisería La Esquina"; nunca un cliente real), 1 a 3 productos típicos del rubro "producto | cantidad" (ej. "Tornillos 8 mm | 2")]. "objeto" = un producto del rubro. Dura entre 3 y 6 s: arrancala donde la voz cuenta cómo pide el cliente o cómo te llega el pedido.
- producto: LA CAPTURA REAL del producto (la planilla de verdad del rubro, con sus datos), con zoom y un recuadro. "textos": [qué se ve (máx 26 caracteres, ej. "Tu caja del día", "Lista con precio nuevo"), opcional un dato que se lee en la captura]. Dura entre 4 y 7 s: arrancala donde la voz dice qué hace el producto. SOLO si el pedido lo marca como OBLIGATORIO.
- celdas: planilla con celdas que se llenan. "textos": 2 a 5 filas "etiqueta | valor" (la primera puede ser el encabezado). Sin cifras de ventas inventadas.

Reglas:
- Cada escena tiene "desde": el NÚMERO de la primera palabra del guion con la que arranca. La primera escena arranca en 0 y es el gancho, visible desde el primer cuadro: SIEMPRE «titular», 1 o 2 líneas de máximo 18 caracteres, la idea en letras gigantes (con objeto 3D si suma). Tiene que decir PARA QUIÉN es (el rubro: "Ferreterías", "Tu rotisería") y el problema o resultado: quien la ve medio segundo sabe si le habla a él.
- Una escena cada ~2 a 2,8 s (para una voz de ~19 s son entre 6 y 9 escenas). NINGUNA puede durar más de 3 s (salvo «demo», de 3 a 6 s): el "desde" de la escena siguiente tiene que estar a menos de 3 s del de la actual. Una frase larga se reparte en 2 escenas.
- Seguí el FORMATO: usá las plantillas que se sugieren para ese formato. Variá: no repitas la misma plantilla dos veces seguidas y usá al menos 4 distintas.
- La escena del remate (la frase justo después de una pausa "...") es una escena propia, limpia y fuerte: un titular corto.
- Quien habla es quien describe el brief: respetá su persona (singular o plural) y su forma de hablar en los textos de pantalla.
- Los textos en pantalla resumen o refuerzan lo que se dice, no copian la frase entera. Mismo idioma y voz que el brief, ortografía perfecta con tildes, sin emojis, sin números de teléfono.
- "objeto" (opcional en todas las plantillas, obligatorio en "objeto"): el nombre EN INGLÉS de un emoji estándar de Unicode que ilustre
  literalmente lo que se dice en esa escena, ej. "sun", "mobile phone", "money bag", "globe showing americas", "hammer and wrench",
  "alarm clock", "shopping cart", "light bulb", "thinking face", "rocket", "package", "chart increasing", "droplet", "brain".
  Se dibuja como objeto 3D. Poné "objeto" en al menos la mitad de las escenas: lo concreto retiene mucho más que el texto solo.
- Objetos del RUBRO del reel, no genéricos: ropa -> "t-shirt", "dress", "high-heeled shoe"; taller -> "automobile", "wrench";
  comida -> "hamburger", "pizza"; salud -> "tooth", "stethoscope"; ferretería -> "nut and bolt", "hammer". "mobile phone" solo
  cuando se habla del celular, y ningún objeto más de 2 veces por reel (el crítico marca los íconos genéricos más que cualquier otra cosa).
- Variedad: nunca más de 2 escenas "titular" seguidas; alterná plantillas para que cada corte se vea distinto.
- "resaltar": lista de 1 o 2 palabras (exactas, tal como están en "textos") para destacar.
- "icono": uno de esta lista exacta: {iconos}

Respondé SOLO con este JSON:
{{"escenas": [{{"desde": 0, "plantilla": "objeto", "textos": ["..."], "icono": "store", "objeto": "sun", "resaltar": ["..."]}}]}}"""


class EscenasError(ValueError):
    pass


def _validar(d, palabras, dur_voz: float, brief: str = "", estricto: bool = False, exigir_demo: bool = False,
            exigir_producto: bool = False) -> list[dict]:
    try:
        esc = _validar_esquema(d, palabras, dur_voz, brief, estricto, exigir_demo, exigir_producto)
    except (TypeError, AttributeError, KeyError) as exc:  # el modelo devolvió algo con otra forma
        raise EscenasError(f"formato inesperado ({exc})")
    return _partir(esc, palabras, dur_voz)


NUMEROS = {"uno": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7",
           "ocho": "8", "nueve": "9", "diez": "10", "once": "11", "doce": "12", "quince": "15", "veinte": "20",
           "treinta": "30", "cuarenta": "40", "cincuenta": "50", "cien": "100", "mil": "1000"}


def _cifras(t: str) -> set[str]:
    """Cifras del texto; los números escritos en letras cuentan igual ("cuatro" = "4")."""
    letras = {NUMEROS[w] for w in re.findall(r"[a-záéíóúñ]+", t.lower()) if w in NUMEROS}
    return {re.sub(r"[.,]", "", n) for n in re.findall(r"\d[\d.,]*", t)} | letras


GANCHO_MAX = 18


def _problemas(esc: list[dict], palabras, dur_voz: float, brief: str, exigir_demo: bool = False,
               exigir_producto: bool = False) -> list[str]:
    """Lo que el crítico marcaba siempre: textos largos (se cortan o salen chiquitos), cifras inventadas
    y escenas de más de 3 s (se parten en fragmentos sueltos)."""
    fuente = _cifras(" ".join(p.texto for p in palabras) + " " + brief)
    out = []
    for i, e in enumerate(esc):
        tope = MAX_CHARS.get(e["plantilla"], 28)
        for t in e["textos"]:
            if len(t) > tope:
                out.append(f"escena {i} ({e['plantilla']}): «{t}» tiene {len(t)} caracteres, máximo {tope}")
            raras = _cifras(t) - fuente
            if raras:
                out.append(f"escena {i}: «{t}» usa cifras que no están en el guion ni en el brief ({', '.join(sorted(raras))})")
        fin = esc[i + 1]["desde"] if i + 1 < len(esc) else None
        dur = (palabras[fin].inicio if fin is not None else dur_voz) - palabras[e["desde"]].inicio
        if e["plantilla"] in LARGAS:
            lo, hi = LARGAS[e["plantilla"]]
            if not lo - 0.3 <= dur <= hi + 0.3:
                out.append(f"escena {i} («{e['plantilla']}») dura {dur:.1f} s: tiene que durar entre {lo:.0f} y {hi:.0f} s (mové el «desde» de la siguiente)")
        elif dur > MAX_SEG + 0.5:
            t0 = palabras[e["desde"]].inicio
            corte = next((w for w in range(e["desde"] + 1, fin or len(palabras)) if palabras[w].inicio - t0 > MAX_SEG - 0.3), None)
            out.append(f"escena {i} dura {dur:.1f} s (máximo 3 s): agregá una escena nueva que arranque en la palabra {corte}"
                       if corte else f"escena {i} dura {dur:.1f} s: partila en dos (máximo 3 s)")
    # El crítico pide siempre lo mismo en el primer cuadro: una idea en letras gigantes, no un objeto con un rótulo chico.
    if esc and (esc[0]["plantilla"] != "titular" or len(esc[0]["textos"]) > 2 or any(len(t) > GANCHO_MAX for t in esc[0]["textos"])):
        out.append(f"escena 0 (el gancho): tiene que ser «titular» con 1 o 2 líneas de máximo {GANCHO_MAX} caracteres, "
                   "la idea del gancho en letras gigantes (sumale un objeto 3D si querés)")
    out += [f"escenas {i - 1} y {i} usan las dos «{e['plantilla']}»: cambiá una por otra plantilla (nunca la misma dos veces seguidas)"
            for i, e in enumerate(esc) if i and e["plantilla"] == esc[i - 1]["plantilla"]][:3]
    if exigir_demo and not any(e["plantilla"] == "demo" for e in esc):
        out.append("falta una escena «demo» (el producto funcionando: catálogo -> pedido armado al WhatsApp) de 3 a 6 s, "
                   "donde la voz cuenta cómo pide el cliente o cómo le llega el pedido")
    if exigir_producto and not any(e["plantilla"] == "producto" for e in esc):
        out.append("falta una escena «producto» (la captura real de la planilla) de 4 a 7 s, donde la voz dice qué hace")
    if exigir_producto and any(e["plantilla"] == "celdas" for e in esc):  # una tabla inventada al lado de la real confunde
        out.append("con la captura real no va «celdas» (planilla inventada): cambiala por otra plantilla")
    if not exigir_producto and any(e["plantilla"] == "producto" for e in esc):
        out.append("«producto» solo va cuando hay captura real: cambiala por otra plantilla")
    usos = collections.Counter(e["objeto"].lower() for e in esc if e.get("objeto"))
    out += [f"el objeto «{o}» aparece {n} veces: máximo 2, usá otros del rubro" for o, n in usos.items() if n > 2]
    return out


def _validar_esquema(d, palabras, dur_voz: float, brief: str = "", estricto: bool = False, exigir_demo: bool = False,
                     exigir_producto: bool = False) -> list[dict]:
    """Valida el JSON del modelo contra el esquema y los tiempos. Corrige lo menor; falla en lo grave."""
    iconos = set(animado.iconos_disponibles())
    esc = d.get("escenas") if isinstance(d, dict) else None
    if not isinstance(esc, list) or not 4 <= len(esc) <= 24:  # 45 s con escenas de ≤3 s piden hasta ~22
        raise EscenasError("tiene que haber entre 4 y 24 escenas")
    out, previo = [], -1
    for i, e in enumerate(esc):
        if not isinstance(e, dict):
            raise EscenasError(f"la escena {i} no es un objeto")
        pl = ALIAS.get(str(e.get("plantilla", "")).lower().strip(), str(e.get("plantilla", "")).lower().strip())
        textos = e.get("textos")
        if isinstance(textos, str):
            textos = [textos]
        if not isinstance(textos, list) or not [t for t in textos if isinstance(t, str) and t.strip()]:
            raise EscenasError(f"escena {i}: «textos» tiene que ser una lista de textos")
        textos = [t.strip() for t in textos if isinstance(t, str) and t.strip()]
        # Fallas menores (plantilla rara, pocos o muchos textos): la escena se simplifica a titular, no se descarta todo.
        if pl not in PLANTILLAS or len(textos) < PLANTILLAS[pl][0]:
            pl = "titular"
        lo, hi, defecto = PLANTILLAS[pl]
        textos = textos[:hi]
        desde = e.get("desde")
        if not isinstance(desde, int) or isinstance(desde, bool) or not 0 <= desde < len(palabras):
            raise EscenasError(f"escena {i}: «desde» tiene que ser un número de palabra entre 0 y {len(palabras) - 1}")
        if desde <= previo:
            raise EscenasError(f"escena {i}: «desde» tiene que ser mayor que el de la anterior")
        previo = desde
        ic = e.get("icono")
        ic = ic[0] if isinstance(ic, list) and ic else ic
        icono = ic if isinstance(ic, str) and ic in iconos else defecto
        resaltar = e.get("resaltar") or []
        if isinstance(resaltar, str):
            resaltar = [resaltar]
        lista_iconos = [x for x in (e.get("iconos") or []) if isinstance(x, str) and x in iconos] if pl == "flujo" else []
        objeto = e.get("objeto") if isinstance(e.get("objeto"), str) else ""
        out.append({"desde": desde, "plantilla": pl, "textos": textos, "icono": icono,
                    "iconos": lista_iconos, "resaltar": [str(r) for r in resaltar][:3], "objeto": objeto.strip()[:40]})
    if out[0]["desde"] != 0:
        out[0]["desde"] = 0
    if out[0]["plantilla"] != "titular":  # el gancho siempre en letras gigantes, aunque el modelo no lo respete
        out[0] = {**out[0], "plantilla": "titular", "textos": [t[:GANCHO_MAX].rsplit(" ", 1)[0] if len(t) > GANCHO_MAX else t
                                                              for t in out[0]["textos"][:2]]}
    if estricto and (prob := _problemas(out, palabras, dur_voz, brief, exigir_demo, exigir_producto)):
        raise EscenasError("; ".join(prob[:8]))
    return out


def tiempos(esc: list[dict], palabras, dur_voz: float) -> list[tuple[float, float]]:
    ini = [0.0 if i == 0 else max(0.0, palabras[e["desde"]].inicio - 0.04) for i, e in enumerate(esc)]
    return [(ini[i], ini[i + 1] if i + 1 < len(esc) else dur_voz) for i in range(len(esc))]


def _partir(esc: list[dict], palabras, dur_voz: float) -> list[dict]:
    """Una escena que dura más de ~3 s se corta: la plantilla queda al principio y el resto de la
    frase sigue como titular simple (así nunca hay una imagen quieta de más de 3 s)."""
    ciclo = ["zap", "search", "check", "store", "wallet", "smartphone"]
    out, k = [], 0
    for i, e in enumerate(esc):
        out.append(e)
        ini_i = esc[i]["desde"]
        fin_i = esc[i + 1]["desde"] if i + 1 < len(esc) else len(palabras)
        t0 = palabras[ini_i].inicio
        t1 = palabras[fin_i].inicio if fin_i < len(palabras) else dur_voz
        n = int((t1 - t0) / MAX_SEG) + (1 if (t1 - t0) % MAX_SEG > 0.4 else 0)
        if t1 - t0 <= MAX_SEG + 0.1 or n < 2 or (e["plantilla"] in LARGAS and t1 - t0 <= LARGAS[e["plantilla"]][1] + 0.3):
            continue
        cortes = []
        for j in range(1, n):
            objetivo = t0 + (t1 - t0) * j / n
            idx = min(range(ini_i + 1, fin_i), key=lambda w: abs(palabras[w].inicio - objetivo), default=None)
            if idx is not None and (not cortes or idx > cortes[-1]):
                cortes.append(idx)
        for c, idx in enumerate(cortes):
            hasta = cortes[c + 1] if c + 1 < len(cortes) else fin_i
            frase = [p.texto.strip(",;.…") for p in palabras[idx:hasta]][:6]
            mitad = (len(frase) + 1) // 2 if len(frase) > 3 else len(frase)
            lineas = [" ".join(frase[:mitad]), " ".join(frase[mitad:])] if mitad < len(frase) else [" ".join(frase)]
            out.append({"desde": idx, "plantilla": "titular", "textos": lineas, "icono": ciclo[k % len(ciclo)],
                        "iconos": [], "resaltar": []})
            k += 1
    return out


def _guion_numerado(palabras) -> str:
    return "\n".join(f"{i}\t{p.inicio:.1f} s\t{p.texto}" for i, p in enumerate(palabras))


def _fallback(palabras) -> list[dict]:
    """Escenas simples de texto (titular + ícono) cortadas por frases, cada ≤3 s. Nunca falla."""
    ciclo = ["message-circle", "search", "zap", "store", "smartphone", "check", "clock", "wallet"]
    esc, ini = [], 0
    for i, p in enumerate(palabras):
        acumulado = p.fin - palabras[ini].inicio
        fin_frase = bool(re.search(r"[.?!…:]$", p.texto)) and acumulado > 1.2
        if i - ini + 1 >= 6 or acumulado > 2.4 or fin_frase or i == len(palabras) - 1:
            frase = [x.texto.strip(",;.") for x in palabras[ini:i + 1]]
            mitad = (len(frase) + 1) // 2 if len(frase) > 3 else len(frase)
            lineas = [" ".join(frase[:mitad]), " ".join(frase[mitad:])] if mitad < len(frase) else [" ".join(frase)]
            esc.append({"desde": ini, "plantilla": "titular", "textos": lineas, "icono": ciclo[len(esc) % len(ciclo)],
                        "iconos": [], "resaltar": []})
            ini = i + 1
    return esc


def generar(cfg: Config, datos: dict, palabras, dur_voz: float,
            arreglos: list[str] | None = None) -> tuple[list[dict], list[tuple[float, float]], str]:
    """Devuelve (escenas, tramos[(ini, fin)], origen). origen: 'llm' o 'fallback'."""
    brief = cfg.marca.read_text(encoding="utf-8")
    sistema = PROMPT.format(iconos=", ".join(animado.iconos_disponibles())) + "\n\nBrief de la marca o canal:\n" + brief
    fmt = datos.get("formato")
    combo = (datos.get("combo") or "").split("/")
    exigir_demo = len(combo) == 3 and combo[1] in ANGULOS_DEMO
    caps = capturas(cfg, datos)
    exigir_producto = bool(caps)
    sug = guion.formatos(cfg).get(fmt, {}).get("escenas", "")
    usuario = ("Guion (número, segundo, palabra):\n" + _guion_numerado(palabras) +
               f"\n\nDuración de la voz: {dur_voz:.1f} s. Título del reel: {datos.get('titulo', '')}"
               f"\nFORMATO: {fmt or 'libre'}. Escenas sugeridas: {sug}"
               f"\nESTILO visual: {datos.get('estilo_visual', '')}"
               + ("\nOBLIGATORIO: una escena «demo» (el producto funcionando)." if exigir_demo else "")
               + (f"\nOBLIGATORIO: una escena «producto» de 4 a 7 s con la captura real. Muestra {que_muestra(cfg, datos) or ', '.join(c.stem for c in caps)}. "
                  "Sus textos nombran eso, no otra cosa." if exigir_producto else ""))
    if arreglos:  # correcciones del crítico visual sobre la versión anterior
        usuario += ("\n\nEl director revisó la versión anterior y pidió estos cambios (aplicalos todos):\n- "
                    + "\n- ".join(arreglos) + "\nVersión anterior: " + json.dumps(datos.get("visuales", []), ensure_ascii=False))
    error = ""
    for intento in range(3):
        pedido = usuario if not error else (
            usuario + f"\n\nTu respuesta anterior no pasó la validación: {error}. Corregila y devolvé el JSON completo.")
        try:
            # Los 2 primeros intentos exigen largo, cifras y duración; el último acepta lo que se pueda arreglar.
            esc = _validar(llm.chat_json(cfg, sistema, pedido, temperature=0.7, paso="escenas"), palabras, dur_voz, brief + json.dumps(datos, ensure_ascii=False), estricto=intento < 2, exigir_demo=exigir_demo, exigir_producto=exigir_producto)
            _poner_capturas(esc, caps)
            for e in esc:
                e["consulta"] = combo[0] in cfg.perfil.get("demo_consulta", [])
            return esc, tiempos(esc, palabras, dur_voz), "llm"
        except EscenasError as exc:
            error = str(exc)
            print(f"   (escenas: {error[:200]}; {'reintento' if intento < 2 else 'uso escenas simples'})")
        except llm.LLMError as exc:
            error = str(exc)
            break
    esc = _fallback(palabras)
    return esc, tiempos(esc, palabras, dur_voz), "fallback"


def _poner_capturas(esc: list[dict], caps: list) -> None:
    """La escena «producto» lleva las URI de la captura real (en cada ronda del crítico, no solo la primera:
    sin esto la ronda 2 salía en blanco y se descartaba). Sin captura no puede quedar vacía: pasa a titular."""
    uris = [c.as_uri() for c in caps]
    for e in esc:
        if e["plantilla"] == "producto":
            e.update({"capturas": uris} if uris else {"plantilla": "titular"})


def _captura(cfg: Config, datos: dict) -> dict:
    """{"archivo", "que"} del producto real del reel, o {} si el ángulo no lo pide o el tema no tiene captura."""
    combo = (datos.get("combo") or "").split("/")
    if combo[0] == "producto" and len(combo) == 2:  # reel de un producto de la tienda (--producto)
        return {"archivo": combo[1], "que": ""}
    if len(combo) == 3 and combo[1] in cfg.perfil.get("producto_real", {}).get("angulos", []):
        c = cfg.perfil.get("capturas", {}).get(combo[0])
        return {"archivo": c, "que": ""} if isinstance(c, str) else (c or {})
    return {}


def capturas(cfg: Config, datos: dict) -> list:
    """PNG del producto real del reel (vacío si no corresponde)."""
    slug = _captura(cfg, datos).get("archivo", "")
    if not slug:
        return []
    exacta = cfg.capturas / f"{slug}.png"  # una hoja puntual ("…-2")
    return [exacta] if exacta.exists() else sorted(cfg.capturas.glob(f"{slug}-*.png"))[:2]


def que_muestra(cfg: Config, datos: dict) -> str:
    """Qué hace la hoja que se ve en pantalla: el guion y las escenas cuentan eso y nada más."""
    return _captura(cfg, datos).get("que", "") if capturas(cfg, datos) else ""


def a_json(esc: list[dict]) -> str:
    return json.dumps(esc, ensure_ascii=False)
