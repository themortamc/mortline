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
