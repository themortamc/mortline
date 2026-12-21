from types import SimpleNamespace as N
from mortline import escenas
P=[N(texto=w,inicio=i*0.4,fin=i*0.4+0.35) for i,w in enumerate("te armo la demo en 24 a 72 horas gratis para tu negocio hoy mismo".split())]
ok={"escenas":[{"desde":0,"plantilla":"titular","textos":["Tu demo gratis"],"icono":"zap"},{"desde":4,"plantilla":"dato","textos":["24 a 72 hs","demo lista"]},{"desde":8,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":10,"plantilla":"pasos","textos":["Elegís","Te llega"]},{"desde":12,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"}]}
assert len(escenas._validar(ok,P,5.0,"",True))>=2
mal={"escenas":[{"desde":0,"plantilla":"titular","textos":["Un texto larguísimo que no entra en pantalla"],"icono":"zap"},{"desde":4,"plantilla":"dato","textos":["18 a 55 hs","demo"]},{"desde":8,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":10,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":12,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"}]}
try: escenas._validar(mal,P,5.0,"",True); raise SystemExit("debió fallar")
except escenas.EscenasError as e: print("OK estricto:",e)
print("OK laxo:",len(escenas._validar(mal,P,5.0,"",False)))
rep={"escenas":[{"desde":d,"plantilla":"objeto","textos":["Hoy"],"icono":"zap","objeto":"mobile phone"} for d in (0,3,6,9)]}
try: escenas._validar(rep,P,5.0,"",True); raise SystemExit("debió fallar por objeto repetido")
except escenas.EscenasError as e: assert "mobile phone" in str(e); print("OK objeto repetido")


# 2026-12-08: "cuatro minutos" en el guion y "4 minutos" en pantalla es la misma cifra (antes se rechazaba).
from mortline.escenas import _cifras
assert "4" in _cifras("Audios de cuatro minutos") and _cifras("Audios de 4 minutos") <= _cifras("Audios de cuatro minutos")
print("cifras en letras OK")


# 2026-12-08: el gancho (escena 0) tiene que ser un titular corto; un objeto con rótulo chico no frena el scroll.
from mortline.escenas import _problemas, GANCHO_MAX
class _P:  # palabra con tiempo, como las de Whisper
    def __init__(s, t, i): s.texto, s.inicio = t, i
_pal = [_P(f"p{k}", k * 0.4) for k in range(10)]
_ok = [{"plantilla": "titular", "textos": ["¿Aún en papel?"], "desde": 0}, {"plantilla": "objeto", "textos": ["x"], "desde": 5}]
_mal = [{"plantilla": "objeto", "textos": ["x"], "desde": 0}, {"plantilla": "titular", "textos": ["y"], "desde": 5}]
assert not any("gancho" in p for p in _problemas(_ok, _pal, 4.0, ""))
assert any("gancho" in p for p in _problemas(_mal, _pal, 4.0, ""))
assert any("gancho" in p for p in _problemas([{**_ok[0], "textos": ["x" * (GANCHO_MAX + 1)]}, _ok[1]], _pal, 4.0, ""))
print("gancho OK")
# Misma plantilla dos veces seguidas: el validador lo marca (el crítico lo resta siempre).
assert any("seguidas" in p for p in _problemas([_ok[0], {**_ok[0], "desde": _ok[1]["desde"]}], _pal, 4.0, ""))
assert not any("seguidas" in p for p in _problemas(_ok, _pal, 4.0, ""))
# 2026-12-08: celdas de hasta 32 y ticket de hasta 28 caracteres se ven bien (medido en neon y planilla); más que eso no.
from mortline.escenas import MAX_CHARS
assert MAX_CHARS["celdas"] == 32 and MAX_CHARS["ticket"] == 28


# 2026-12-15: reels de catálogo/demo/menú tienen que mostrar el producto funcionando (escena «demo» de 3 a 6 s).
_larga = [_P(f"p{k}", k * 0.4) for k in range(30)]  # 12 s de voz
_sin_demo = [{"plantilla": "titular", "textos": ["Ferreterías"], "desde": 0}, {"plantilla": "chat", "textos": ["a", "b"], "desde": 6},
             {"plantilla": "titular", "textos": ["c"], "desde": 12}, {"plantilla": "objeto", "textos": ["d"], "desde": 18}, {"plantilla": "titular", "textos": ["e"], "desde": 24}]
assert any("«demo»" in p for p in _problemas(_sin_demo, _larga, 12.0, "", exigir_demo=True))
assert not any("«demo»" in p for p in _problemas(_sin_demo, _larga, 12.0, "", exigir_demo=False))
_con_demo = [_sin_demo[0], {"plantilla": "demo", "textos": ["Ferretería del barrio", "Tornillos | 2"], "desde": 6},
             {"plantilla": "titular", "textos": ["c"], "desde": 18}, {"plantilla": "objeto", "textos": ["d"], "desde": 24}]
assert not any("demo" in p or "dura" in p for p in _problemas(_con_demo, _larga, 12.0, "", exigir_demo=True))  # 4,8 s de demo está bien
_demo_corta = [_sin_demo[0], {**_con_demo[1], "desde": 6}, {"plantilla": "titular", "textos": ["c"], "desde": 9}]
assert any("«demo»" in p and "dura" in p for p in _problemas(_demo_corta, _larga, 12.0, "", exigir_demo=True))  # 1,2 s no alcanza
_partida = escenas._partir([{**e, "icono": "zap", "iconos": [], "resaltar": []} for e in _con_demo], _larga, 12.0)
assert [(e["plantilla"], e["desde"]) for e in _partida][1:3] == [("demo", 6), ("titular", 18)]  # la demo no se parte
print("demo OK")


# 2026-12-21: en reels de planillas tiene que verse la CAPTURA REAL (escena «producto», 4 a 7 s); una tabla inventada no alcanza.
_prod = [_sin_demo[0], {"plantilla": "producto", "textos": ["Tu caja del día"], "desde": 6},
         {"plantilla": "titular", "textos": ["c"], "desde": 18}, {"plantilla": "objeto", "textos": ["d"], "desde": 24}]
assert any("«producto»" in p for p in _problemas(_sin_demo, _larga, 12.0, "", exigir_producto=True))  # falta
assert not any("producto" in p or "dura" in p for p in _problemas(_prod, _larga, 12.0, "", exigir_producto=True))  # 4,8 s OK
assert any("solo va cuando hay captura" in p for p in _problemas(_prod, _larga, 12.0, "", exigir_producto=False))
_prod_corta = [_sin_demo[0], {**_prod[1], "desde": 6}, {"plantilla": "titular", "textos": ["c"], "desde": 10}]
assert any("«producto»" in p and "dura" in p for p in _problemas(_prod_corta, _larga, 12.0, "", exigir_producto=True))  # 1,6 s
_partida = escenas._partir([{**e, "icono": "zap", "iconos": [], "resaltar": []} for e in _prod], _larga, 12.0)
assert [(e["plantilla"], e["desde"]) for e in _partida][1:3] == [("producto", 6), ("titular", 18)]  # no se parte
from mortline import critica
_v = [{"plantilla": p} for p in ("titular", "producto", "objeto", "chat")]
_tr = [(0, 2), (2, 7.5), (7.5, 9), (9, 11)]
assert critica.chequeos_escenas(_v, _tr, 11, exigir_producto=True)[0]["producto_real"] is False  # sin capturas cargadas
_v[1]["capturas"] = ["file:///x.png"]
_c = critica.chequeos_escenas(_v, _tr, 11, exigir_producto=True)[0]
assert _c["producto_real"] and _c["ritmo"], _c  # 5,5 s de producto real no rompe el ritmo
assert "producto_real" not in critica.chequeos_escenas(_v, _tr, 11)[0]
print("producto real OK")

# Captura por perfil: el ángulo «planillas» la pide; «catalogo» no. El perfil puede elegir una hoja puntual.
from mortline import config as _config
_cfg = _config.cargar("mortups")
if _cfg.capturas.exists():  # en otra PC sin productos-mortups no hay capturas
    _k = escenas.capturas(_cfg, {"combo": "kioscos/planillas/cliente-tipo"})
    assert [p.name for p in _k] == ["caja-y-vencimientos-kiosco-2.png"], _k
    assert "caja del día" in escenas.que_muestra(_cfg, {"combo": "kioscos/planillas/cliente-tipo"})
    assert escenas.capturas(_cfg, {"combo": "distribuidoras/planillas/x"}) == []  # sin captura legible: no se exige
    assert escenas.capturas(_cfg, {"combo": "kioscos/catalogo/cliente-tipo"}) == []
    assert len(escenas.capturas(_cfg, {"combo": "ferreterias/planillas/x"})) == 1
    print("capturas por perfil OK")

# Subtítulos: mientras hay un titular grande, se callan (dos textos con la misma frase confundían).
import tempfile
from pathlib import Path
from mortline import subtitulos
_ws = [subtitulos.Palabra(texto=w, inicio=i * 0.5, fin=i * 0.5 + 0.4, escena=0) for i, w in enumerate("uno dos tres cuatro cinco seis".split())]
_f = Path(tempfile.mkdtemp()) / "s.ass"
subtitulos.escribir_ass(_ws, _f, hasta=3.0, mudos=[(0.0, 1.4)])
_txt = _f.read_text(encoding="utf-8")
assert "uno" not in _txt and "cuatro" in _txt, _txt[-300:]
print("subtítulos mudos OK")
# Con la planilla real en pantalla, una tabla «celdas» inventada al lado la repite y se ve falsa (reel del 2026-12-21).
assert any("«celdas»" in p for p in _problemas(_prod[:2] + [{"plantilla": "celdas", "textos": ["a | b", "c | d"], "desde": 18}], _larga, 12.0, "", exigir_producto=True))
assert not any("«celdas»" in p for p in _problemas(_prod, _larga, 12.0, "", exigir_producto=True))
print("sin celdas inventadas OK")
# gem 2026-12-21: en las rondas del crítico la escena «producto» se rehacía sin captura (salía en blanco).
_e = [{"plantilla": "producto", "textos": ["x"]}, {"plantilla": "titular", "textos": ["y"]}]
escenas._poner_capturas(_e, [Path("/tmp/a.png")])
assert _e[0]["capturas"] == ["file:///tmp/a.png"] and "capturas" not in _e[1]
_e = [{"plantilla": "producto", "textos": ["x"]}]
escenas._poner_capturas(_e, [])
assert _e[0]["plantilla"] == "titular"
print("capturas en cada ronda OK")
