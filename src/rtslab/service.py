"""Orquestación de la app: detectar -> deduplicar (SHA-256) -> parsear -> métricas -> guardar.
No contiene algoritmos: usa parse_replay y compute tal cual. Los originales solo se leen ('rb')."""
import time
from collections import Counter
from pathlib import Path
from .events.parse import parse_replay
from .ingest.completeness import assess
from .ingest import ingest as I
from .metrics.metrics import compute
from .storage import results as S

APP_VERSION = "alpha-0.2"
RESULT_SCHEMA = 4  # 4: ok exige final confirmado; añade estados de cierre y `completeness`. 3: rating del leaderboard y ganador solo en duelo confirmado
SETTLE_S = 60  # un archivo modificado hace menos de esto puede seguir escribiéndose: no es una partida finalizada


def latest_replay(replay_dir, settle_s=SETTLE_S, now=None):
    """Última partida MP finalizada (por fecha de modificación) o None. Ignora archivos aún recientes."""
    now = time.time() if now is None else now
    fs = [p for p in I.scan(replay_dir) if p.name.startswith("MP Replay") and now - p.stat().st_mtime >= settle_s]
    return fs[-1] if fs else None


def _clean(tabs):
    """Solo las tablas que muestra la UI; los dicts del motor ya son JSON-serializables salvo tipos raros (default=str)."""
    return {k: tabs[k] for k in ("age_ups", "idle_tc", "build_order", "production_orders", "research_orders")}


def analyze(path, data_dir, my_profile_ids=(), force=False):
    """Devuelve (estado, resultado). estado: 'nuevo' | 'duplicado'. Una partida que no se puede leer
    se guarda igualmente con status 'no_usable' (sin métricas) para que el historial lo explique."""
    path = Path(path); digest = I.sha256(path); mid = digest[:16]
    old = S.load(data_dir, mid)
    if old and not force:
        return "duplicado", old
    r = parse_replay(path, my_profile_ids)
    known = next((x for x in I.load_manifest(Path(data_dir) / "raw" / "manifest.jsonl") if x["sha256"] == digest), None)
    played = known["source_mtime"] if known else time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(path.stat().st_mtime))  # la copia en raw no conserva la fecha original
    m = r["meta"]
    completeness = assess(m)
    status = {"complete": "ok", "awaiting_end": "incompleta",
              "end_unverified": "final_no_verificado", "unreadable": "no_usable"}[completeness.state]
    res = dict(match_id=mid, sha256=digest, file=path.name, size=path.stat().st_size,
               played_at=played,
               analyzed_at=time.strftime("%Y-%m-%dT%H:%M:%S"), app_version=APP_VERSION,
               status=status, completeness={"state": completeness.state, "reasons": list(completeness.reasons)}, meta=m,
               players=[{k: p.get(k) for k in ("number", "civ", "civ_id", "rating_postgame", "rank_postgame")} for p in r["players"]],
               tables={}, action_counts=[], calibration=None, result_schema=RESULT_SCHEMA, activity=[])
    if status == "ok":
        tabs, cal = compute(r)
        res.update(tables=_clean(tabs), calibration=cal,
                   action_counts=[dict(player=p, action=a, n=n) for (p, a), n in sorted(Counter((e["player"], e["action"]) for e in r["events"]).items())])
        res["activity"] = [dict(player=p, minute=mi, n=n) for (p, mi), n in sorted(Counter((e["player"], e["t_ms"] // 60000) for e in r["events"]).items())]
        res["timeline_extra"] = [dict(t_ms=e["t_ms"], player=e["player"], action=e["action"]) for e in r["events"] if e["action"] in ("RESIGN", "DELETE", "BUY", "SELL", "TOWN_BELL")]
        I.ingest([path], Path(data_dir) / "raw", Path(data_dir) / "raw" / "manifest.jsonl")  # copia verificada de la partida válida
    elif status == "final_no_verificado":
        I.ingest([path], Path(data_dir) / "raw", Path(data_dir) / "raw" / "manifest.jsonl")
    S.save(data_dir, res)
    return "nuevo", res


def import_raw(data_dir, my_profile_ids=()):
    """Analiza las partidas ya ingeridas en data/raw (manifiesto). No toca el replay_dir ni las 95 históricas."""
    raw = Path(data_dir) / "raw"; out = []
    for row in I.load_manifest(raw / "manifest.jsonl"):
        out.append((row["name"],) + analyze(raw / row["name"], data_dir, my_profile_ids)[:1])
    return out


def reanalyze(match_id, data_dir, my_profile_ids=()):
    """Recalcula un resultado ya guardado desde su copia en data/raw (p. ej. tras cambiar el esquema)."""
    old = S.load(data_dir, match_id)
    if not old:
        raise KeyError(match_id)
    return analyze(Path(data_dir) / "raw" / old["file"], data_dir, my_profile_ids, force=True)[1]
