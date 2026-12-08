"""Compara guiones de mortline: FreeLLMAPI vs Opus 5.5 (effort medium, vía `claude -p`).
Mismo pipeline (escribir + editor + largo + crítico), mismos pedidos. Jueces cruzados al final.
Uso: uv run python bench/opus_vs_free.py  → bench/resultados.json"""
import json, subprocess, sys, time
from pathlib import Path
from mortline import config, llm, guion, critica
from mortline.historial import Historial

CASOS = [("top3-errores", "ferreterias"), ("cliente-tipo", "indumentaria"), ("mito-verdad", "gimnasios")]
_chat_free = llm.chat
STATS = {"llamadas": 0, "seg": 0.0, "in": 0, "out": 0, "usd": 0.0, "fallos": 0}

def chat_opus(cfg, system, user, temperature=0.9):
    t = time.time()
    r = subprocess.run(["claude", "-p", "--model", "opus", "--effort", "medium", "--output-format", "json",
                        "--tools", "", "--setting-sources", "", "--strict-mcp-config", "--system-prompt", system],
                       input=user, capture_output=True, text=True, timeout=600)
    STATS["llamadas"] += 1; STATS["seg"] += time.time() - t
    d = json.loads(r.stdout)
    u = d["usage"]
    STATS["in"] += u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"]
    STATS["out"] += u["output_tokens"]; STATS["usd"] += d.get("total_cost_usd") or 0
    if d.get("is_error") or not d.get("result"):
        STATS["fallos"] += 1; raise llm.LLMError(str(d.get("terminal_reason")))
    llm.ULTIMO_MODELO[0] = "opus-5.5-medium"
    return d["result"]

def chat_free(cfg, system, user, temperature=0.9):
    t = time.time(); STATS["llamadas"] += 1
    try: return _chat_free(cfg, system, user, temperature)
    finally: STATS["seg"] += time.time() - t

def correr(nombre, fn, cfg, hist):
    llm.chat = fn; out = []
    for formato, rubro in CASOS:
        for k in STATS: STATS[k] = 0
        t = time.time()
        try:
            d = guion.escribir(cfg, hist, rubro=rubro, formato=formato, estilo="editorial")
            err = None
        except Exception as e:
            d, err = None, repr(e)
        out.append({"motor": nombre, "formato": formato, "rubro": rubro, "seg_total": round(time.time() - t),
                    "stats": dict(STATS), "error": err, "guion": d})
        print(nombre, formato, rubro, "ok" if d else err, dict(STATS), flush=True)
    return out

def juzgar(cfg, res):
    brief = cfg.marca.read_text(encoding="utf-8")
    for jn, fn in (("juez_free", chat_free), ("juez_opus", chat_opus)):
        llm.chat = fn
        for r in res:
            if not r["guion"]: continue
            notas = []
            for _ in range(2 if jn == "juez_free" else 1):
                try: notas.append(critica.guion(cfg, r["guion"], brief, f"{r['formato']} para {r['rubro']}")["puntaje"])
                except Exception as e: print(jn, "falló", e)
            r[jn] = round(sum(notas) / len(notas), 2) if notas else None

if __name__ == "__main__":
    cfg = config.cargar("mortups"); hist = Historial(cfg.datos, cfg.perfil["nombre"])
    res = correr("free", chat_free, cfg, hist) + correr("opus", chat_opus, cfg, hist)
    juzgar(cfg, res)
    Path(__file__).with_name("resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("listo")
