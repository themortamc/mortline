"""mortline: un comando, un reel.

    mortline                      elige solo un tema nuevo y hace el reel
    mortline "tema libre"         reel sobre ese tema
    mortline --rubro ferreterias  tema nuevo, pero de ese tema del perfil
    mortline --perfil ejemplo     usa perfiles/ejemplo (brief, temas, llamados, logo)
    mortline --cantidad 3         hace 3 reels seguidos (temas distintos)
    mortline --estilo-visual neon --formato mito-verdad
    mortline --rehacer "Título del reel"
    mortline historial            lista lo que ya se hizo
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path

from . import animado, clips, critica, escenas, guion, llm, musica, publicacion, sfx, subtitulos, temas, video, voz
from .config import Config, cargar
from .historial import Historial


def _slug(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:48] or "reel"


def nombre_archivo(datos: dict) -> str:
    """Nombre del video = su título (el de la caja de arriba), apto para cualquier sistema."""
    titulo = (datos.get("titulo") or datos.get("tema") or "reel").strip()
    titulo = re.sub(r'[\\/:*?"<>|\n\r\t]+', " ", titulo)
    titulo = titulo.replace("¿", "").replace("¡", "")
    titulo = re.sub(r"\s+", " ", titulo).strip(" .")
    return titulo[:80] or "reel"


def _paso(n: int, texto: str) -> None:
    print(f"\033[38;2;139;44;255m●\033[0m [{n}/6] {texto}", flush=True)


def _recortar_silencio(entrada: Path, salida: Path) -> None:
    """La voz tiene que arrancar en el cuadro 1: saca el silencio inicial."""
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(entrada), "-af",
         "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,"
         "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.25,areverse",
         str(salida)],
        check=True,
    )


MAX_RONDAS_VIDEO = 2


def _carpeta_final(cfg: Config, titulo: str) -> Path:
    """Carpeta del reel terminado: se llama igual que el título; si ya existe, " (2)", " (3)"."""
    carpeta, n = cfg.salida / titulo, 2
    while carpeta.exists():
        carpeta = cfg.salida / f"{titulo} ({n})"
        n += 1
    return carpeta


class ReelFlojo(RuntimeError):
    pass


def hacer_reel(cfg: Config, hist: Historial, tema: str | None, rubro: str | None,
               voz_nombre: str | None, con_musica: bool, producto: str | None = None,
               estilo: str = "animado", estilo_visual: str | None = None, formato: str | None = None,
               sin_sfx: bool = False, sin_critica: bool = False) -> Path:
    t0 = time.time()
    ev = temas.elegir(hist, estilo_visual, permitidos=cfg.perfil.get("estilos_visuales")) if estilo == "animado" else None
    # Pedido libre: el formato lo elige la IA al escribir (si no se fuerza con --formato).
    fm = formato if (tema and not producto) else guion.elegir_formato(cfg, hist, formato)
    trabajo, previo = None, None
    try:
        for intento in range(3):  # el guion nuevo + hasta 2 reintentos si la locución no llega a 30 s
            _paso(1, f"Escribiendo el guion con {_llm_nombre(cfg)}…" if not previo else
                  f"Reescribo el guion más largo (reintento {intento} de 2)…")
            datos = guion.escribir(cfg, hist, tema=tema, rubro=rubro, producto=producto, estilo=estilo,
                                   formato=fm, ampliar=previo, criticar=not sin_critica)
            datos["estilo_visual"] = ev
            fm = datos.get("formato") or fm
            print(f"   Tema: {datos['tema']}\n   Gancho: {datos['gancho']}\n   Llamado: {datos['cta']}"
                  f"\n   Formato: {fm} · estilo visual: {ev or 'clips'} · {guion.contar_palabras(datos)} palabras")
            if trabajo is None:
                trabajo = cfg.datos / "trabajo" / f"{datetime.now():%Y-%m-%d_%H%M}_{_slug(datos['tema'])}"
                (trabajo / ".tmp").mkdir(parents=True, exist_ok=True)
            (trabajo / "guion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
            _paso(2, f"Grabando la voz con {voz.proveedor(cfg)} ({voz_nombre or cfg.voz})…")
            voz.generar(cfg, guion.texto_locucion(datos), trabajo / ".tmp" / "voz_cruda.wav", voz_nombre)
            datos["voz_proveedor"] = voz.ULTIMO
            _recortar_silencio(trabajo / ".tmp" / "voz_cruda.wav", trabajo / "voz.wav")
            dur = video.duracion(trabajo / "voz.wav")
            print(f"   {dur:.1f} s de locución")
            n_pal = guion.contar_palabras(datos)
            if n_pal / dur < guion.VEL_MIN:  # Gemini TTS a veces sale muy lenta (2,2 pal/s): una regrabación, me quedo con la más ágil
                print(f"   (voz lenta: {n_pal / dur:.1f} palabras/s; la grabo de nuevo)")
                otra = trabajo / ".tmp" / "voz_otra.wav"
                voz.generar(cfg, guion.texto_locucion(datos), trabajo / ".tmp" / "voz_cruda2.wav", voz_nombre)
                _recortar_silencio(trabajo / ".tmp" / "voz_cruda2.wav", otra)
                if (d2 := video.duracion(otra)) < dur:
                    shutil.move(otra, trabajo / "voz.wav")
                    dur = d2
                    print(f"   {dur:.1f} s de locución")
            if dur >= guion.MIN_VOZ:
                break
            if intento == 2:
                raise RuntimeError(
                    f"La locución dura {dur:.1f} s y el mínimo es {guion.MIN_VOZ:.0f} s, incluso después de 2 reintentos "
                    "pidiendo un guion más largo. No relleno con silencio ni estiro la placa: probá de nuevo o con otro tema.")
            print(f"   (menos de {guion.MIN_VOZ:.0f} s: pido un guion más largo)")
            previo = (datos, dur)
        reel = _armar(cfg, hist, datos, trabajo, voz_nombre, con_musica, producto, t0, estilo=estilo, estilo_visual=ev,
                      sin_sfx=sin_sfx, sin_critica=sin_critica)
        nota = (datos.get("critica_video") or {}).get("puntaje")
        if duras := critica.fallas_duras(datos.get("critica_video")):
            shutil.rmtree(reel.parent, ignore_errors=True)
            raise ReelFlojo(f"falla dura del crítico ({', '.join(duras)}): lo descarto")
        if (datos.get("critica_video") or {}).get("criterios", {}).get("voz_natural") == 0:
            print("   ⚠ VOZ ROBÓTICA: salió con Gemini TTS directo. Configurá GGNARRATOR_URL en .env antes de publicar este reel.")
        if nota is not None and nota < critica.NOTA_MINIMA:
            shutil.rmtree(reel.parent, ignore_errors=True)
            raise ReelFlojo(f"el crítico le dio {nota}/10 (mínimo {critica.NOTA_MINIMA}): lo descarto")
        return reel
    except BaseException:
        if trabajo:
            shutil.rmtree(trabajo, ignore_errors=True)  # no dejar reels a medio hacer
        raise


def _armar(cfg, hist, datos, trabajo, voz_nombre, con_musica, producto, t0, rehacer=False,
           estilo="animado", estilo_visual=None, sin_sfx=False, sin_critica=False) -> Path:
    """Arma el reel a partir de la carpeta de trabajo (guion + voz) y lo deja en su carpeta final."""
    tmp = trabajo / ".tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    (trabajo / "guion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")

    audio = trabajo / "voz.wav"
    if audio.exists():
        _paso(2, "Reutilizo la voz que ya estaba grabada…")
    else:
        _paso(2, f"Grabando la voz con {voz.proveedor(cfg)} ({voz_nombre or cfg.voz})…")
        voz.generar(cfg, guion.texto_locucion(datos), tmp / "voz_cruda.wav", voz_nombre)
        datos["voz_proveedor"] = voz.ULTIMO
        _recortar_silencio(tmp / "voz_cruda.wav", audio)
    dur_voz = video.duracion(audio)
    print(f"   {dur_voz:.1f} s de locución")
    if dur_voz < guion.MIN_VOZ:
        print(f"   ⚠ dura menos de {guion.MIN_VOZ:.0f} s (voz reutilizada de un reel anterior)")

    _paso(3, "Sincronizando subtítulos palabra por palabra (Whisper)…")
    textos = [e["texto"] for e in datos["escenas"]]
    palabras = subtitulos.alinear(cfg, audio, textos)
    tramos = subtitulos.tramos_escenas(palabras, len(textos), dur_voz)

    if estilo == "animado":
        _paso(4, f"Diseñando las escenas animadas con {_llm_nombre(cfg)}…")
        if rehacer and datos.get("visuales"):
            visuales, origen = datos["visuales"], "guardadas"
            tr_vis = escenas.tiempos(visuales, palabras, dur_voz)
        else:
            visuales, tr_vis, origen = escenas.generar(cfg, datos, palabras, dur_voz)
        datos["visuales"] = visuales
        (trabajo / "guion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"   {len(visuales)} escenas ({origen}): " + ", ".join(v["plantilla"] for v in visuales))
        materiales, creditos = [], []
    else:
        _paso(4, f"Buscando clips libres en {clips.proveedor(cfg)}…")
        usados = hist.clips_usados()
        materiales, creditos = [], []
        caps = clips.capturas(cfg, producto, tmp / "capturas") if producto else []
        n_cap = 0
        for (ini, fin), escena in zip(tramos, datos["escenas"]):
            n = video.tomas_por_escena(fin - ini)
            if escena["buscar"].strip().upper() == "CAPTURA" and caps:
                mats = [caps[(n_cap + j) % len(caps)] for j in range(min(n, len(caps)))]
                n_cap += 1
                materiales.append(mats)
                creditos += [m.credito for m in mats]
                print(f"   «captura de la planilla»: {len(mats)} imagen(es)")
                continue
            if escena["buscar"].strip().upper() == "CAPTURA":
                escena["buscar"] = "small business owner laptop"
            mats = clips.buscar(cfg, escena["buscar"], n, (fin - ini) / n + 1, usados, tmp / "clips")
            if not mats:
                mats = clips.buscar(cfg, "small business shop", n, 3, usados, tmp / "clips")
            if not mats and materiales:
                mats = materiales[-1]
            if not mats:
                raise RuntimeError(f"No encontré material para «{escena['buscar']}».")
            usados |= {m.id for m in mats}
            materiales.append(mats)
            creditos += [m.credito for m in mats]
            print(f"   «{escena['buscar']}»: {len(mats)} clip(s)")

    tema_musical = musica.elegir(cfg.musica) if con_musica else None

    _paso(5, "Armando el video (cortes, placa final, música, subtítulos)…")
    # Carpeta final: se llama como el título del video; al rehacer se reutiliza la que ya tenía.
    titulo_arch = nombre_archivo(datos)
    nueva = not (rehacer and datos.get("carpeta_final") and (cfg.salida / datos["carpeta_final"]).is_dir())
    final = _carpeta_final(cfg, titulo_arch) if nueva else cfg.salida / datos["carpeta_final"]
    final.mkdir(parents=True, exist_ok=True)
    try:
        inicio_placa = video.cuando_placa(tramos, dur_voz)
        ass = tmp / "subtitulos.ass"
        reel = final / f"{titulo_arch}.mp4"
        for viejo in final.glob("*.mp4"):  # al rehacer, no dejar el video anterior con otro nombre
            if viejo != reel:
                viejo.unlink()
        if estilo == "animado":
            def _render(visuales, tr_vis, salida):
                consulta = (datos.get("combo") or "").split("/")[0] in cfg.perfil.get("demo_consulta", [])
                visuales = [{**v, "consulta": consulta} for v in visuales]  # acá y no en escenas.generar: --rehacer usa las guardadas
                # subtítulos por ronda: solo en escenas sin frase propia (si no, dos textos compiten)
                subtitulos.escribir_ass(palabras, ass, hasta=inicio_placa, titulo="", estilo=estilo_visual,
                                        mudos=[t for t, v in zip(tr_vis, visuales) if v["plantilla"] not in escenas.CON_SUBTITULOS])
                total = dur_voz + video.COLA
                lista = []
                for v, (ini, fin) in zip(visuales, tr_vis):
                    if lista and ini >= inicio_placa - 0.4:
                        break  # la placa final tapa lo que queda
                    lista.append({**v, "ini": ini, "fin": fin})
                lista[-1]["fin"] = inicio_placa
                # Cámara y sonido: sacudón + golpe en las escenas de impacto, destello después del gancho, whoosh en cada corte.
                for i, v in enumerate(lista):
                    v["kick"] = i > 0 and v["plantilla"] in ("dato", "mito")
                eventos = [(v["ini"], "golpe" if v["kick"] else "destello" if i == 1 else "corte")
                           for i, v in enumerate(lista) if i > 0] + [(inicio_placa, "placa")]
                pista_sfx = None if sin_sfx else sfx.pista(eventos, dur_voz + video.COLA, tmp / "sfx.wav")
                placa = {"ini": inicio_placa, "llamado": _cta(cfg, datos)["placa"], "web": cfg.web,
                         "pastilla": _cta(cfg, datos).get("pastilla", ""),  # llamado fijo durante el reel (la mayoría se va antes del final)
                         "logo": str(cfg.logo or ""),
                         "precio": _precio_txt(cfg, producto),
                         # palabras con su segundo: la palabra en pantalla salta cuando la voz la dice
                         "voz": [[round(w.inicio, 2), w.texto] for w in palabras]}
                t_r = time.time()
                mudo = tmp / "mudo.mp4"
                desb = render[:] = animado.renderizar(lista, placa, total, cfg.assets, tmp, mudo, estilo=estilo_visual,
                                          cuadro_portada=(-0.5, tmp / "portada_fondo.jpg"))
                print(f"   Render de {total * animado.FPS:.0f} cuadros en {time.time() - t_r:.0f} s")
                for d in desb[:6]:
                    print(f"   ⚠ {'palabras pegadas' if d[1] == 'pegadas' else 'posible desborde'}: {d}")
                total = video.mezclar(mudo=mudo, voz=audio, ass=ass, musica=tema_musical, assets=cfg.assets,
                                      trabajo=tmp, salida=salida, total=total, sfx=pista_sfx)
                return total

            # Crítico visual: mira el reel y, si no llega al umbral, rehace las escenas con sus arreglos.
            # Siempre gana la mejor ronda (la primera compite), así nunca sale peor que sin crítico.
            render: list = []  # lo que midió el navegador en la última ronda (pegadas, desbordes)
            rondas = None if sin_critica else []
            for ronda in range(1 + (MAX_RONDAS_VIDEO if rondas is not None else 0)):
                if ronda:
                    arreglos = rondas[-1][1].get("arreglos") or []
                    _paso(4, f"Rehago las escenas con los arreglos del crítico (ronda {ronda + 1})…")
                    visuales, tr_vis, origen = escenas.generar(cfg, {**datos, "visuales": visuales}, palabras, dur_voz,
                                                               arreglos=arreglos)
                    print(f"   {len(visuales)} escenas ({origen}): " + ", ".join(v["plantilla"] for v in visuales))
                salida = tmp / f"ronda{ronda}.mp4"
                total = _render(visuales, tr_vis, salida)
                if rondas is None:
                    break
                asentados = [ini + min(2.0, 0.85 * (fin - ini)) for ini, fin in tr_vis if ini < inicio_placa - 0.4]
                c = critica.video(cfg, salida, datos, tmp, asentados=asentados + [inicio_placa + 1.0],
                                  escenas=(visuales, tr_vis, inicio_placa, bool(escenas.capturas(cfg, datos))), palabras=palabras,
                                  render=render)
                if c is None:
                    print("   (sin crítico visual: hace falta GEMINI_API_KEY)")
                    break
                critica.mostrar(f"video (ronda {ronda + 1})", c)
                rondas.append((c["puntaje"], c, salida, visuales, total))
                if critica.aprobado(c):
                    break
                if len(rondas) > 1 and c["puntaje"] <= rondas[-2][0] and not critica.fallas_duras(c):
                    break  # la corrección no mejoró: otra ronda es ~100 s más y casi nunca sube
            if rondas:
                # gana la mejor ronda sin fallas duras (si todas tienen, la de mejor nota, y después se descarta)
                nota, c, salida, visuales, total = max(rondas, key=lambda r: (not critica.fallas_duras(r[1]), r[0]))
                datos["visuales"], datos["critica_video"] = visuales, c
                # Barrera para mejorar el pipeline: cada crítica queda registrada para buscar problemas que se repiten.
                with open(cfg.datos / "criticas.jsonl", "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"fecha": f"{datetime.now():%Y-%m-%d %H:%M}", "titulo": datos.get("titulo"),
                                         "estilo": estilo_visual, "formato": datos.get("formato"), "nota": nota,
                                         "rondas": [r[0] for r in rondas], "arreglos": c.get("arreglos") or []},
                                        ensure_ascii=False) + "\n")
                print(f"   Me quedo con la versión de {nota}/10")
            shutil.move(str(salida), reel)
        else:
            subtitulos.escribir_ass(palabras, ass, hasta=inicio_placa, titulo=datos.get("titulo", ""))
            total = video.armar(
                tramos=tramos, materiales=materiales, voz=audio, dur_voz=dur_voz, ass=ass,
                musica=tema_musical, assets=cfg.assets, llamado=_cta(cfg, datos)['placa'], web=cfg.web, logo=cfg.logo,
                precio=_precio_txt(cfg, producto), trabajo=tmp, salida=reel,
            )

        _paso(6, "Guardando caption, créditos e historial…")
        (final / "caption.txt").write_text(publicacion.caption(cfg, datos, producto), encoding="utf-8")
        fondo = tmp / "portada_fondo.jpg"
        publicacion.portada(cfg, datos, materiales, final / "portada.jpg", tmp,
                            fondo=fondo if estilo == "animado" and fondo.exists() else None,
                            estilo=estilo_visual if estilo == "animado" else None)
    except BaseException:
        if nueva:
            shutil.rmtree(final, ignore_errors=True)
        raise
    if tema_musical:
        creditos.append(f"Música: {tema_musical.name}")
    (trabajo / "creditos.txt").write_text("\n".join(dict.fromkeys(creditos)) + "\n", encoding="utf-8")
    datos["carpeta_final"] = final.name
    (trabajo / "guion.json").write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    if rehacer:
        print(f"\n✅ Rehecho en {time.time() - t0:.0f} s\n   {reel}")
        return reel
    hist.agregar({
        "combo": datos.get("combo"), "tema": datos["tema"], "gancho": datos["gancho"],
        "titulo": datos.get("titulo", ""), "cta": datos["cta"], "voz": voz_nombre or datos.get("voz") or "",
        "clips": sorted({m.id for ms in materiales for m in ms}), "duracion": total, "estilo": estilo,
        "estilo_visual": estilo_visual, "formato": datos.get("formato"),
        "carpeta": str(final), "trabajo": str(trabajo),
    })
    if os.environ.get("MORTLINE_GIT_PUSH") == "1":
        _guardar_en_github(hist.path)
    print(f"\n✅ Listo en {time.time() - t0:.0f} s · {total:.1f} s de reel\n   {reel}\n   Caption: {final / 'caption.txt'}")
    if llm.OPUS_GASTO["llamadas"]:
        print(f"   Opus: {llm.OPUS_GASTO['llamadas']} llamadas (≈ USD {llm.OPUS_GASTO['usd']:.2f} de límite del plan)")
        llm.OPUS_GASTO.update(llamadas=0, usd=0.0)
    return reel


def _buscar_trabajo(cfg: Config, ref: str) -> Path:
    """Encuentra la carpeta de trabajo a partir del título, la carpeta final o la carpeta de trabajo."""
    p = Path(ref).expanduser()
    if p.is_dir() and (p / "guion.json").exists():
        return p.resolve()
    nombre = p.name or ref
    candidatas = []
    base = cfg.datos / "trabajo"
    for g in sorted(base.glob("*/guion.json")) if base.exists() else []:
        d = json.loads(g.read_text(encoding="utf-8"))
        if nombre in (g.parent.name, d.get("carpeta_final")):
            return g.parent  # coincidencia exacta con la carpeta final o la de trabajo
        if nombre in (d.get("titulo"), nombre_archivo(d)):
            candidatas.append(g.parent)
    if not candidatas:
        raise SystemExit(f"No encontré el reel «{ref}»: pasá el título, la carpeta final o la carpeta de trabajo.")
    return candidatas[-1]


def _precio_txt(cfg, producto) -> str:
    if not producto:
        return ""
    p = guion.datos_producto(cfg, producto)
    return ("$" + f"{p['precio']:,}".replace(",", ".") + " · pago único") if p.get("precio") else ""


def _llm_nombre(cfg: Config) -> str:
    return "Gemini" if cfg.llm_proveedor == "gemini" else "FreeLLMAPI"


def _cta(cfg: Config, datos: dict) -> dict:
    """Llamado del reel; si un reel viejo tiene uno que el perfil ya no tiene, usa el primero."""
    todos = guion.ctas(cfg)
    return todos.get(datos.get("cta")) or next(iter(todos.values()))


def _guardar_en_github(historial: Path) -> None:
    """Sube el historial al repo para que no se pierda (si falla, sigue sin cortar el reel)."""
    from .config import ROOT

    git = ["git", "-C", str(ROOT)]
    try:
        subprocess.run([*git, "add", str(historial)], check=True, capture_output=True, timeout=30)
        hay = subprocess.run([*git, "diff", "--cached", "--quiet"], capture_output=True, timeout=30)
        if hay.returncode == 0:
            return
        subprocess.run([*git, "commit", "-m", "historial: nuevo reel"], check=True, capture_output=True, timeout=30)
        subprocess.run([*git, "push", "-q"], check=True, capture_output=True, timeout=90)
        print("   Historial guardado en GitHub.")
    except (subprocess.SubprocessError, OSError):
        print("   (No pude subir el historial a GitHub; queda guardado en el repo local.)")


def _historial(hist: Historial) -> None:
    if not hist.reels:
        print("Todavía no hiciste ningún reel.")
        return
    for i, r in enumerate(hist.reels, 1):
        print(f"{i:3}. {r['fecha'][:16]}  {r.get('estilo_visual') or '-':10} {r.get('formato') or '-':18} {r.get('combo') or 'tema libre':34}  {r['gancho']}")


def main(argv: list[str] | None = None) -> int:
    from .config import perfiles

    ap = argparse.ArgumentParser(prog="mortline", description="Reels verticales automáticos para cualquier marca o temática.")
    ap.add_argument("tema", nargs="?", help='tema libre, o "historial"')
    ap.add_argument("--perfil", choices=perfiles(), help="perfil de perfiles/<nombre> (o MORTLINE_PERFIL; por defecto mortups)")
    ap.add_argument("--rubro", "--tema-perfil", dest="rubro", help="elegir uno de los [temas] del perfil")
    ap.add_argument("--voz", help="voz de Gemini TTS (Puck, Kore, Charon, Fenrir, Zephyr, Leda, Aoede…)")
    ap.add_argument("--cantidad", type=int, default=1, help="cuántos reels hacer seguidos")
    ap.add_argument("--sin-musica", action="store_true", help="sin música de fondo")
    ap.add_argument("--sin-critica", action="store_true", help="sin el crítico (más rápido, sin reintentos de calidad)")
    ap.add_argument("--sin-sfx", action="store_true", help="sin efectos de sonido (whoosh en los cortes, golpes)")
    ap.add_argument("--estilo", choices=["animado", "stock"], default=None,
                    help="animado: motion graphics propios (por defecto); stock: clips de bancos libres")
    ap.add_argument("--estilo-visual", choices=temas.ROTABLES, dest="estilo_visual",
                    help="estilo visual del reel animado (si no, rota solo y no repite los últimos 4): " + ", ".join(temas.ROTABLES))
    ap.add_argument("--formato", help="formato narrativo (si no, rota solo y no repite los últimos 4): "
                    + ", ".join(sorted(guion.FORMATOS)) + " y los [formatos_extra] del perfil")
    ap.add_argument("--rehacer", metavar="TÍTULO", help="rehace un reel con la misma voz y guion: título, carpeta final o carpeta de trabajo")
    ap.add_argument("--producto", help="reel de un producto digital de la tienda (slug, ej: calculadora-de-precios)")
    args = ap.parse_args(argv)

    cfg = cargar(args.perfil)
    hist = Historial(cfg.datos, cfg.perfil["nombre"])
    args.estilo = args.estilo or cfg.perfil.get("estilo", "animado")
    if args.rubro and args.rubro.split("/")[0] not in cfg.perfil["temas"]:
        ap.error(f"el perfil {cfg.perfil['nombre']} no tiene el tema «{args.rubro}»: " + ", ".join(cfg.perfil["temas"]))
    if args.formato and args.formato not in guion.formatos(cfg):
        ap.error(f"formato desconocido «{args.formato}»: " + ", ".join(guion.formatos(cfg)))
    if args.producto and cfg.perfil["nombre"] != "mortups":
        ap.error("--producto es solo para el perfil mortups")
    if args.rehacer:
        trabajo = _buscar_trabajo(cfg, args.rehacer)
        datos = json.loads((trabajo / "guion.json").read_text(encoding="utf-8"))
        datos.setdefault("cta", next(iter(cfg.perfil["ctas"])))
        datos.setdefault("gancho", datos["escenas"][0]["texto"])
        ev = args.estilo_visual or datos.get("estilo_visual") or temas.ROTABLES[sum(map(ord, nombre_archivo(datos))) % len(temas.ROTABLES)]
        datos["estilo_visual"] = ev
        datos.setdefault("formato", None)
        producto = (datos.get("combo") or "").removeprefix("producto/") if str(datos.get("combo", "")).startswith("producto/") else None
        _armar(cfg, hist, datos, trabajo, args.voz, not args.sin_musica, producto, time.time(), rehacer=True,
               estilo=args.estilo, estilo_visual=ev, sin_sfx=args.sin_sfx, sin_critica=True)
        return 0
    if args.tema == "historial":
        _historial(hist)
        return 0
    errores = 0
    for i in range(args.cantidad):
        if args.cantidad > 1:
            print(f"\n━━━ Reel {i + 1} de {args.cantidad} ━━━")
        try:
            for vuelta in range(3):  # un reel flojo se descarta y se hace otro (tema nuevo), hasta 2 veces
                try:
                    hacer_reel(cfg, hist, args.tema, args.rubro, args.voz, not args.sin_musica, args.producto, args.estilo,
                               args.estilo_visual, args.formato, sin_sfx=args.sin_sfx,
                               sin_critica=args.sin_critica)
                    break
                except ReelFlojo as exc:
                    if vuelta == 2:
                        raise
                    print(f"\n♻️  {exc}. Hago otro ({vuelta + 1} de 2)…")
        except Exception as exc:  # seguir con el próximo si se hace una tanda
            errores += 1
            print(f"\n❌ {exc}", file=sys.stderr)
            if args.cantidad == 1:
                return 1
    return 1 if errores == args.cantidad else 0


if __name__ == "__main__":
    raise SystemExit(main())
