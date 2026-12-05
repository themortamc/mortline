from types import SimpleNamespace as N
from mortline import escenas
P=[N(texto=w,inicio=i*0.4,fin=i*0.4+0.35) for i,w in enumerate("te armo la demo en 24 a 72 horas gratis para tu negocio hoy mismo".split())]
ok={"escenas":[{"desde":0,"plantilla":"titular","textos":["Tu demo gratis"],"icono":"zap"},{"desde":4,"plantilla":"dato","textos":["24 a 72 hs","demo lista"]},{"desde":8,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":10,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":12,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"}]}
assert len(escenas._validar(ok,P,5.0,"",True))>=2
mal={"escenas":[{"desde":0,"plantilla":"titular","textos":["Un texto larguísimo que no entra en pantalla"],"icono":"zap"},{"desde":4,"plantilla":"dato","textos":["18 a 55 hs","demo"]},{"desde":8,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":10,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"},{"desde":12,"plantilla":"titular","textos":["Hoy mismo"],"icono":"zap"}]}
try: escenas._validar(mal,P,5.0,"",True); raise SystemExit("debió fallar")
except escenas.EscenasError as e: print("OK estricto:",e)
print("OK laxo:",len(escenas._validar(mal,P,5.0,"",False)))
rep={"escenas":[{"desde":d,"plantilla":"objeto","textos":["Hoy"],"icono":"zap","objeto":"mobile phone"} for d in (0,3,6,9)]}
try: escenas._validar(rep,P,5.0,"",True); raise SystemExit("debió fallar por objeto repetido")
except escenas.EscenasError as e: assert "mobile phone" in str(e); print("OK objeto repetido")
