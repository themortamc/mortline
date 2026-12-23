"""Elige un tema que no se haya hecho y escribe el guion con FreeLLMAPI."""

from __future__ import annotations

import json
import random
import re
import statistics

from . import llm
from .config import Config
from .historial import Historial

# Formatos narrativos: cada uno cambia la estructura del guion y qué escenas conviene mostrar.
FORMATOS = {
    "problema-solucion": dict(
        guion="Problema concreto y cotidiano de la audiencia -> lo que le cuesta -> giro -> cómo se resuelve -> cierre.",
        escenas="Gancho titular; el problema con 'chat' o 'antes_despues'; la solución con 'flujo'; un detalle con 'pasos' o 'dato'; remate titular."),
    "mito-verdad": dict(
        guion="Arrancá con una creencia equivocada muy común en la audiencia sobre el tema; desarmala con la verdad y una prueba concreta; cierre.",
        escenas="Usá la plantilla 'mito' (mito tachado y la verdad) para el mito principal; 'dato' o 'flujo' para la prueba; remate titular."),
    "top3-errores": dict(
        guion="Los 3 errores más comunes que comete la audiencia con el tema, dichos como 'primer error', 'segundo error', 'tercer error', cada uno concreto, y qué hacer en cambio.",
        escenas="Gancho titular con el número; una escena 'titular' por error (con 'Error 1', 'Error 2'...) o 'mito'; 'pasos' para resumir; remate titular."),
    "cliente-tipo": dict(
        guion="El día del espectador contado EN SEGUNDA PERSONA (vos, sin nombre propio ni cifras inventadas): su problema de todos los días, qué hace el producto concretamente (qué cargás y qué te muestra) y qué cambia. Nunca la historia de un tercero («un almacenero», «pensá en…»): le hablás a él (2026-12-21).",
        escenas="'chat' para el cliente que pregunta, 'antes_despues', 'ticket' o 'flujo' para lo que cambió; remate titular."),
    "antes-despues": dict(
        guion="Contraste de un día antes y después (de aplicarlo, saberlo o tenerlo); dos o tres contrastes concretos, uno por frase.",
        escenas="'antes_despues' al menos dos veces con contrastes distintos; 'dato' o 'ticket'; remate titular."),
    "tutorial-3-pasos": dict(
        guion="Tutorial de 3 pasos numerados que la audiencia puede aplicar hoy ('primero', 'segundo', 'tercero'), y recién al final la marca (si el brief vende algo).",
        escenas="'pasos' para el panorama; una escena por paso ('celdas', 'ticket', 'chat' o 'titular'); remate titular."),
    "dato-sorprendente": dict(
        guion="Un dato o hecho llamativo y verificable (de los hechos del brief o de sentido común, sin porcentajes ni cifras inventadas), por qué importa y qué hacer.",
        escenas="'dato' para la cifra del brief; 'grafico' o 'antes_despues' para la consecuencia; remate titular."),
    # Fórmula medida en 20 shorts animados virales (claude-animated-shorts, MIT): paradoja → escalada → "¿sabés por qué?" → analogía → remate.
    "paradoja": dict(
        guion="Gancho: una paradoja dicha como hecho, sin introducción (algo que suena absurdo o imposible pero es real). "
              "Ambiente en una o dos frases concretas, en presente. Escalada en 3 o 4 momentos, cada uno un poco más grande. "
              "Una pregunta de misterio ('¿Y sabés por qué?'). El mecanismo real explicado con UNA analogía cotidiana "
              "('es como cuando...'). Remate irónico corto antes del llamado. Nunca describas lo que ya se ve en pantalla.",
        escenas="Gancho 'titular' fuerte; 'antes_despues' o 'chat' para la escalada; 'titular' con icono 'circle-help' "
                "para la pregunta; 'flujo' para la analogía; 'mito' o 'dato' para el remate."),
    "pregunta": dict(
        guion="Abrí con una pregunta directa que la audiencia se conteste 'sí, me pasa'; encadená una o dos preguntas más y respondelas; el cierre vuelve a la pregunta.",
        escenas="'titular' con icono 'circle-help' para las preguntas; 'chat' para la respuesta; 'flujo' o 'pasos' para la solución; remate titular."),
}

# Llamado para reels de productos de la tienda (solo perfil mortups, con --producto).
CTA_PRODUCTO = {
    "voz": 'invitá a conseguir la planilla en la tienda de mortups.com.ar (el link está en el perfil)',
    "placa": "Conseguila en la tienda",
}


def ctas(cfg: Config) -> dict:
    """Llamados del perfil (un solo llamado por reel; voz, placa y cierre del caption)."""
    return {**cfg.perfil["ctas"], "producto": CTA_PRODUCTO}


def formatos(cfg: Config) -> dict:
    """Formatos narrativos del perfil: los de mortline (o los que limita `formatos`) + `formatos_extra`."""
    base = {k: v for k, v in FORMATOS.items() if k in cfg.perfil.get("formatos", FORMATOS)}
    return {**base, **cfg.perfil.get("formatos_extra", {})}


PRODUCTO = """Este reel vende UN producto digital de la tienda de mortups (no los servicios de web):
Nombre: {nombre}
Qué es: {resumen}
Para quién: {para}
Qué incluye:
{incluye}
Precio: {precio}, pago único (en este reel SÍ podés decir el precio exacto).
Formato: planilla para Excel y Google Sheets, se compra por WhatsApp y te ayudan a dejarla andando.

Reglas extra para este reel:
- El gancho (primera escena) es el problema concreto que resuelve, como lo vive el dueño, en una pregunta
  o una frase que duela ("¿Cobrás en cuotas y no sabés cuánto te queda?"). Nunca empieces explicando la planilla.
- Mostrá 2 o 3 cosas puntuales que hace la planilla (de la lista de qué incluye), con ejemplos concretos.
- Exactamente 2 escenas tienen "buscar": "CAPTURA" (ahí se ve la planilla de verdad en pantalla):
  usalas cuando la frase habla de lo que muestra o calcula la planilla. El resto, búsquedas de stock del rubro.
- La primera y la última escena NUNCA son "CAPTURA" (arrancan y cierran con imagen real del rubro).
- El "buscar" de la primera escena muestra el PROBLEMA del gancho de forma concreta y filmable
  (ej: "notebook handwritten accounts", "calculator receipts", "phone many messages"), no una persona genérica."""

CIERRES_PRODUCTO = ["La conseguís en la tienda de mortups... el link está en el perfil.",
                    "Está en la tienda de mortups, con el link en el perfil.",
                    "Pedila en la tienda de mortups... link en el perfil."]


def datos_producto(cfg: Config, slug: str) -> dict:
    import json

    prods = json.loads(cfg.productos.read_text(encoding="utf-8"))
    for p in prods["productos"]:
        if p["slug"] == slug:
            p["_rubro_txt"] = prods["rubros"].get(p["rubro"], p["rubro"])
            return p
    raise ValueError(f"No existe el producto «{slug}». Opciones: " + ", ".join(p["slug"] for p in prods["productos"]))


def elegir_cta(cfg: Config, hist: Historial, angulo: str | None = None) -> str:
    if propio := cfg.perfil.get("cta_de_angulo", {}).get(angulo):
        return propio
    rot = cfg.perfil["rotacion_ctas"]
    return rot[len(hist.reels) % len(rot)]


SISTEMA = """Sos guionista de reels verticales de 15 a 22 segundos para Instagram y TikTok.
Escribís para la marca o el canal descripto en el brief y respetás TODAS sus reglas (idioma, voz, persona, qué se puede decir).

{brief}

Reglas del guion (pensadas para el algoritmo de Reels/TikTok/Shorts: que lo vean completo y lo compartan):
- Entre 48 y 62 palabras en total (el narrador dice unas 3 palabras por segundo). Corto a propósito: en TikTok la gente
  se va a los 3–7 s y casi nadie llegaba al final de los reels de 35 s (datos reales 2026-12-15).
  Cada frase aporta algo nuevo (ejemplo, detalle concreto del tema, consecuencia); nada de relleno.
- La primera escena es el gancho hablado, dicho en el primer segundo: máximo 10 palabras, concreto del tema, que genere curiosidad o
  identificación inmediata ("me pasa"). Nada de saludos ni presentaciones ("Hola, soy...").
  En las primeras palabras dice PARA QUIÉN es (el rubro: "Si tenés una ferretería...", "Rotiserías:") y el problema o el
  resultado concreto: en 2 segundos el dueño tiene que saber que le habla a él y qué gana.
- Mostrá cómo funciona, no lo describas en abstracto: contá el momento concreto (el cliente elige, toca pedir, al dueño le
  llega el pedido armado) para que se lo pueda imaginar en su negocio.
- 5 a 7 escenas. Cada escena es 1 o 2 frases cortas. Cada escena aporta algo nuevo: no rellenes.
- Seguí la estructura del formato narrativo que se pide, con la marca (si el brief vende algo) recién hacia el final y el llamado como cierre.
  Antes del remate o del giro poné una pausa con "..." (el silencio hace que se escuche mejor).
- Tiene que ser útil o muy identificable, algo que la audiencia quiera mandarle a otra persona.
- La última escena es el llamado que se indica en el pedido (uno solo). Corta y firme.
- Usá "..." para marcar una pausa natural de respiración (máximo 3 en todo el guion).
- Variá el largo de las frases como se habla: al menos 2 frases muy cortas de golpe (de 2 a 6 palabras, por ejemplo "Pasa todos los días." o "Y no cierra.") entre las más largas. Todas del mismo largo suena a lectura.
- Escribí los números como se dicen ("24 a 72 horas", no "24-72 hs").
- "titulo": texto que se ve arriba en pantalla los primeros 3 segundos, máximo 6 palabras.
  Complementa el gancho hablado (no lo repite palabra por palabra) y nombra el rubro.
- "buscar" es una búsqueda EN INGLÉS de 2 o 3 palabras para un banco de videos de stock.
  La PRIMERA palabra es siempre el sujeto o lugar que tiene que verse (barber, kitchen, cashier, mechanic,
  phone, store), y después el detalle: "barber cutting hair", "kitchen chef cooking", "phone typing message".
  algo concreto y filmable que acompañe la frase (ej: "hardware store shelves", "phone whatsapp chat",
  "cashier counter shop"). Nada abstracto ("success", "growth"). Variá las búsquedas entre escenas.
  Al menos la mitad de las escenas tienen que mostrar el tema mismo: el lugar, la persona o el objeto
  del que se habla (ej. barbería: "barber shop", "barber cutting hair"; ferretería: "tools shop", "tools shelf", "screws bolts"
  — nunca "hardware", que trae computadoras).
- "caption": 1 a 3 frases, con la voz del brief, que incluyan las palabras que la audiencia buscaría
  (ej: "catálogo web para ferretería en Mendoza", "vender por WhatsApp"), y una línea final que invite a
  mandárselo a alguien a quien le sirva.
- "hashtags": 3 a 5, específicos (tema, audiencia, ciudad/país si aplica). Nada de #viral ni #fyp.

Respondé SOLO con este JSON:
{{"tema": "...", "titulo": "...", "escenas": [{{"texto": "...", "buscar": "..."}}],
  "caption": "texto para la publicación, 1 a 3 frases con la voz del brief",
  "hashtags": ["#...", "..."]}}"""

EDITOR = """Sos editor de guiones de reels. Recibís un guion en JSON y el brief de la marca.
Revisalo y devolvé el MISMO formato JSON corregido:
- Que respete el brief (sin datos inventados, sin frases de IA, con el idioma, la voz y la persona que pide el brief).
- Que tenga entre 48 y 62 palabras sumando todas las escenas (es un reel de 15 a 22 s).
- Que el "titulo" tenga máximo 6 palabras y no repita literal el gancho hablado.
- Que el gancho (primera escena) sea específico del tema, nombre el rubro, genere curiosidad (no genérico) y tenga máximo 10 palabras.
- Que suene hablado, natural, como lo diría la persona que habla según el brief, no leído.
- Que cada "buscar" sea concreto, filmable y en inglés, de 2 o 3 palabras comunes (ej: "hardware store", "cashier counter").
- Si una escena tiene "buscar": "CAPTURA", dejala exactamente así (ahí va la captura de la planilla).
- Que la última escena mantenga el MISMO llamado que trae el guion (no lo cambies por otro).
- Que todo tenga sentido lógico y sea coherente entre escenas (horarios, situaciones reales del tema).
- Que el "titulo" use palabras reales y comunes, y que se entienda solo.
- Datos exactos del brief, sin redondear ni inventar (plazos, cantidades, nombres).
- Nada de palabras en inglés en el guion, el título ni el caption (no: "ads", "leads"; sí se puede: marketing, WhatsApp, QR).
- Ortografía perfecta con tildes (pizzería, catálogo, también, está).
- Que no haya palabras de otros países (ver la lista de palabras que NO se usan) ni errores de ortografía,
  tampoco en los hashtags.
Si ya está bien, devolvelo igual. Respondé SOLO con el JSON.

Brief:
{brief}"""


def vistas_formato(cfg: Config) -> dict[str, float]:
    """Rendimiento real por formato: primero la retención de TikTok (`retencion_formato.json`, % visto), si no la mediana
    de vistas (`vistas_formato.json`). Lo arma un lector de la plataforma. Vacío si no hay."""
    for nombre in ("retencion_formato.json", "vistas_formato.json"):
        try:
            if d := json.loads((cfg.datos / nombre).read_text()).get("formatos"):
                return d
        except (OSError, ValueError):
            pass
    return {}


def elegir_formato(cfg: Config, hist: Historial, forzado: str | None = None, ultimos: int = 4) -> str:
    """Formato narrativo que no se repita en los últimos `ultimos` reels (o el que se pidió con --formato).
    Con vistas reales por formato, elige más seguido los que rinden; con piso del 25 % para seguir probando los demás."""
    if forzado:
        return forzado
    todos = list(formatos(cfg)) or list(FORMATOS)
    usados = [r.get("formato") for r in hist.reels[-ultimos:]]
    libres = [f for f in todos if f not in usados] or todos
    vistas = vistas_formato(cfg)
    if not vistas or not max(vistas.values()):
        return random.choice(libres)
    piso, sin_datos = max(vistas.values()) * 0.25, statistics.median(vistas.values())
    return random.choices(libres, weights=[max(vistas.get(f, sin_datos), piso) for f in libres])[0]


def elegir_combo(cfg: Config, hist: Historial, formato: str, rubro: str | None = None) -> tuple[str, str]:
    """Tema × ángulo del perfil que no se haya hecho con este formato."""
    usados = hist.combos_usados()
    temas, angulos = cfg.perfil["temas"], cfg.perfil["angulos"]
    solo_en = cfg.perfil.get("solo_en", {})
    if rubro and "/" in rubro:  # «tema/ángulo»: combinación puntual (para rehacer o probar un caso)
        r, sv = rubro.split("/", 1)
        if r not in temas or sv not in angulos:
            raise ValueError(f"«{rubro}» no existe. Temas: {', '.join(temas)}. Ángulos: {', '.join(angulos)}")
        return r, sv
    if rubro and rubro not in temas:
        raise ValueError(f"El perfil no tiene el tema «{rubro}». Opciones: " + ", ".join(temas))
    rubros = [rubro] if rubro else list(temas)
    opciones = [(r, s) for r in rubros for s in angulos
                if not (s in solo_en and r not in solo_en[s]) and f"{r}/{s}/{formato}" not in usados]
    if not opciones:  # todo usado con este formato: se permite repetir la combinación
        opciones = [(r, s) for r in rubros for s in angulos if not (s in solo_en and r not in solo_en[s])]
    if not opciones:
        raise ValueError("Con ese tema no queda ningún ángulo válido (revisá [solo_en] en perfil.toml).")
    # Preferir rubros y servicios que se usaron menos últimamente (variedad de rubro y de tema).
    recientes = [c for c in (x["combo"].split("/") for x in hist.reels[-12:] if x.get("combo")) if len(c) == 3]
    def peso(o):
        return 1 + sum(o[0] == x[0] for x in recientes) * 3 + sum(o[1] == x[1] for x in recientes)
    minimo = min(peso(o) for o in opciones)
    return random.choice([o for o in opciones if peso(o) == minimo])


def contar_palabras(datos: dict) -> int:
    return sum(len(re.findall(r"\w+", e["texto"])) for e in datos["escenas"])


MIN_VOZ = 15.0           # segundos de locución mínimos (2026-12-15: de 30 a 15; ver Investigaciones/2026-12-15 Reels que conviertan)
PALABRAS_SEG = 2.9       # velocidad medida de Gemini TTS (palabras por segundo)
RANGO_PALABRAS = (48, 64)
OBJETIVO_PALABRAS = 56
VEL_MIN = 2.5            # palabras/s: más lento se regraba (el crítico pide 2,6–3,8)


def _cierre_producto(datos: dict, hist: Historial) -> None:
    """Cierre fijo y coherente con la placa; capturas nunca en la primera ni en la última escena."""
    datos["escenas"][-1]["texto"] = CIERRES_PRODUCTO[len(hist.reels) % len(CIERRES_PRODUCTO)]
    for e in (datos["escenas"][0], datos["escenas"][-1]):
        if e["buscar"].strip().upper() == "CAPTURA":
            e["buscar"] = "store owner smiling"
    # Siempre 2 escenas con la planilla real (las del medio), aunque el modelo ponga menos.
    medio = list(range(1, len(datos["escenas"]) - 1))
    con = [i for i in medio if datos["escenas"][i]["buscar"].strip().upper() == "CAPTURA"]
    for i in medio:
        if len(con) >= 2:
            break
        if i not in con:
            datos["escenas"][i]["buscar"] = "CAPTURA"
            con.append(i)
    datos["gancho"] = datos["escenas"][0]["texto"]


def _ajustar_largo(cfg: Config, brief: str, datos: dict, minimo: int, maximo: int, objetivo: int = OBJETIVO_PALABRAS) -> dict:
    """Lleva el guion al largo pedido (hasta 3 intentos) y se queda con el mejor: los modelos gratis suelen acortar."""
    mejor = datos
    for _ in range(3):
        n = contar_palabras(datos)
        if abs(n - objetivo) < abs(contar_palabras(mejor) - objetivo):
            mejor = datos
        if minimo <= n <= maximo:
            return datos
        if n < minimo:
            falta = objetivo - n
            pedido = (f"Este guion tiene {n} palabras y necesito {objetivo}: agregale unas {falta} palabras. "
                      f"Sumá {max(1, falta // 9)} escenas nuevas de 6 a 10 palabras cada una en el medio (ejemplos concretos "
                      "del rubro, una consecuencia, un detalle útil, sin cifras inventadas) y no toques el gancho ni el llamado "
                      "final. Devolvé el JSON completo, con todas las escenas:\n")
        else:
            pedido = f"Este guion tiene {n} palabras; dejalo en unas {objetivo} sin perder el gancho ni el llamado final:\n"
        datos = llm.chat_json(cfg, EDITOR.format(brief=brief), pedido + _dump(datos), temperature=0.6)
    return datos if abs(contar_palabras(datos) - objetivo) <= abs(contar_palabras(mejor) - objetivo) else mejor


def escribir(cfg: Config, hist: Historial, tema: str | None = None, rubro: str | None = None,
             producto: str | None = None, estilo: str = "stock", formato: str | None = None,
             ampliar: tuple[dict, float] | None = None, criticar: bool = True) -> dict:
    """Guion nuevo. Con `ampliar=(guion_anterior, segundos_de_voz)` reescribe el anterior más largo."""
    brief = cfg.marca.read_text(encoding="utf-8")
    if ampliar:
        previo, dur = ampliar
        n = contar_palabras(previo)
        objetivo = min(max(int(19 * n / dur) if dur else OBJETIVO_PALABRAS, n + 6), 70)
        datos = _ajustar_largo(cfg, brief, previo, objetivo - 4, 72, objetivo)
        _validar(datos, estilo)
        for k in ("combo", "cta", "formato", "modelo"):
            datos[k] = previo.get(k)
        if producto:
            _cierre_producto(datos, hist)
        return datos

    fmts = formatos(cfg)
    # Pedido libre sin --formato: la IA elige el formato que mejor le sirve (no se rota a ciegas).
    libre = bool(tema and not formato and not producto)
    formato = formato or (None if libre else elegir_formato(cfg, hist))
    if formato and formato not in fmts:
        raise ValueError(f"Formato desconocido «{formato}». Opciones: " + ", ".join(fmts))
    f = fmts.get(formato) if formato else None
    combo = sv = None
    if producto:
        p = datos_producto(cfg, producto)
        precio = "$" + f"{p['precio']:,}".replace(",", ".") if p.get("precio") else "a consultar"
        pedido = PRODUCTO.format(nombre=p["nombre"], resumen=p["resumen"], para=p["_rubro_txt"],
                                 incluye="\n".join("- " + x for x in p.get("incluye", [])), precio=precio)
        combo = f"producto/{producto}"
    elif tema:
        pedido = (f"PEDIDO DEL USUARIO (manda en tema, enfoque, tono y estilo; el brief manda en datos, voz y lo prohibido):\n{tema}")
    else:
        r, sv = elegir_combo(cfg, hist, formato, rubro)
        combo = f"{r}/{sv}/{formato}"
        pedido = f"Tema (para quién o de qué): {cfg.perfil['temas'][r]}.\nQué mostrar o contar: {cfg.perfil['angulos'][sv]}."
        cap = cfg.perfil.get("capturas", {}).get(r) if sv in cfg.perfil.get("producto_real", {}).get("angulos", []) else None
        if isinstance(cap, dict) and cap.get("que") and (cfg.capturas / f"{cap.get('archivo')}.png").exists():  # el reel muestra esa hoja real: el guion cuenta lo que hace ELLA
            pedido += (f"\nEn pantalla se va a ver la planilla real: {cap['que']}. El guion cuenta lo que hace ESA hoja "
                       "(qué cargás y qué te muestra), no otra función de la planilla.")
    if f:
        pedido += f"\nFormato narrativo ({formato}): {f['guion']}"
    else:
        pedido += ("\nElegí el formato narrativo que mejor sirva al pedido y poné su nombre en \"formato\":\n"
                   + "\n".join(f"- {k}: {v['guion']}" for k, v in fmts.items()))
    if formato == "cliente-tipo":
        pedido += "\nContalo en segunda persona, como el día del que mira (sin nombre propio ni cifras), salvo lo que permita el brief."
    cta = "producto" if producto else elegir_cta(cfg, hist, sv)
    pedido += f"\nLlamado final (última escena): {ctas(cfg)[cta]['voz']}."
    previos = hist.ganchos(30)
    if previos:
        pedido += "\n\nGanchos ya usados (no repitas ni parafrasees ninguno):\n- " + "\n- ".join(previos)
    temas_previos = hist.temas(10)
    if temas_previos:
        pedido += ("\n\nTemas recientes: variá el ángulo, los ejemplos y las situaciones; no uses los mismos:\n- "
                   + "\n- ".join(temas_previos))

    datos = llm.chat_json(cfg, SISTEMA.format(brief=brief), pedido, temperature=1.0, paso="guion")
    if not formato:
        formato = datos.get("formato") if datos.get("formato") in fmts else next(iter(fmts))
    elegido = datos.get("formato")
    datos = llm.chat_json(
        cfg, EDITOR.format(brief=brief), "Guion a revisar:\n" + _dump(datos), temperature=0.4, paso="guion"
    )
    datos = _ajustar_largo(cfg, brief, datos, *RANGO_PALABRAS)
    _validar(datos, estilo)
    # Con Opus, una sola ronda de corrección (en la prueba del 2026-12-07 el bucle largo lo empeoraba), pero el crítico corre
    # siempre: sin él pasaban guiones en tercera persona o que no decían qué hace el producto (2026-12-21).
    if criticar:
        datos = _criticar(cfg, brief, pedido, datos, estilo, rondas=1 if llm.usa_opus("guion") else 3)
    datos["formato_elegido"] = elegido
    if producto:
        _cierre_producto(datos, hist)
    datos["combo"] = combo
    datos["modelo"] = llm.ULTIMO_MODELO[0]
    datos["cta"] = cta
    datos["formato"] = formato
    return datos


def _criticar(cfg: Config, brief: str, pedido: str, datos: dict, estilo: str, rondas: int = 3) -> dict:
    """Crítico exigente: si el guion no llega a UMBRAL_GUION, se reescribe con sus arreglos (hasta `rondas`).
    Se queda con la mejor versión que respete el largo."""
    from . import critica

    mejor, nota_mejor = datos, -1.0
    for ronda in range(rondas + 1):
        try:
            c = critica.guion(cfg, datos, brief, pedido)
        except llm.LLMError as exc:
            # sin crítico no sale ningún reel: antes seguía sin revisar y pasaban guiones confusos (2026-12-21)
            raise RuntimeError(f"El crítico de guion no respondió (ni FreeLLMAPI ni Gemini): {exc}") from exc
        critica.mostrar(f"guion (ronda {ronda + 1})", c)
        datos["critica_guion"] = c
        largo_ok = RANGO_PALABRAS[0] - 6 <= contar_palabras(datos) <= RANGO_PALABRAS[1] + 6
        if c["puntaje"] > nota_mejor and largo_ok:
            mejor, nota_mejor = datos, c["puntaje"]
        if c["puntaje"] >= critica.UMBRAL_GUION or ronda == rondas:
            break
        arreglo = ("Reescribí este guion aplicando TODOS estos arreglos del editor jefe, manteniendo el formato JSON, "
                   f"el largo (~56 palabras) y el llamado final:\n- " + "\n- ".join(c.get("arreglos") or [])
                   + "\n\nGuion:\n" + _dump(datos))
        try:
            nuevo = llm.chat_json(cfg, SISTEMA.format(brief=brief), pedido + "\n\n" + arreglo, temperature=0.8)
            nuevo = _ajustar_largo(cfg, brief, nuevo, *RANGO_PALABRAS)
            _validar(nuevo, estilo)
            datos = nuevo
        except llm.LLMError as exc:
            print(f"   (no pude reescribir: {exc})")
            break
    return mejor


def texto_locucion(datos: dict) -> str:
    return "\n\n".join(e["texto"].strip() for e in datos["escenas"])


def _dump(d: dict) -> str:
    import json

    return json.dumps(d, ensure_ascii=False)


def _validar(d: dict, estilo: str = "stock") -> None:
    if not isinstance(d.get("escenas"), list) or len(d["escenas"]) < 3:
        raise llm.LLMError("El guion vino sin escenas suficientes.")
    for e in d["escenas"]:
        if estilo == "animado":
            e.setdefault("buscar", "")  # el estilo animado no usa clips de stock
        if not e.get("texto") or (estilo != "animado" and not e.get("buscar")):
            raise llm.LLMError("Hay una escena sin texto o sin búsqueda.")
    _acortar_gancho(d)
    d.setdefault("tema", d["escenas"][0]["texto"])
    d["gancho"] = d["escenas"][0]["texto"]
    d.setdefault("titulo", "")
    d.setdefault("caption", "")
    d.setdefault("hashtags", [])


def _acortar_gancho(d: dict, maximo: int = 12) -> None:
    """El gancho tiene que entrar en el primer segundo: si la primera escena es larga, se parte en la primera frase."""
    e = d["escenas"][0]
    if len(re.findall(r"\w+", e["texto"])) <= maximo:
        return
    frases = re.split(r"(?<=[.?!…])\s+", e["texto"].strip())
    if len(frases) > 1 and len(re.findall(r"\w+", frases[0])) <= maximo:
        corte = len(frases[0])
    else:  # una sola frase larga: se corta en la coma más cercana a la palabra 8
        palabras = list(re.finditer(r"\S+", e["texto"]))
        comas = [m.end() for m in palabras[:maximo] if m.group().endswith(",")]
        if not comas or len(palabras) <= maximo:
            return
        corte = comas[-1]
    resto = e["texto"][corte:].strip()
    if resto:
        e["texto"] = e["texto"][:corte].strip()
        d["escenas"].insert(1, {**e, "texto": resto})
