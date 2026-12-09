"""Persistencia del historial de la app: un JSON por partida en data/app/results/<match_id>.json.
La identidad es el SHA-256 del archivo (match_id = sha256[:16], igual que el manifiesto). Escritura atómica."""
import json, os, re
from pathlib import Path
from ..duel import conservative

_ID = re.compile(r"[0-9a-f]{16}")


def _dir(data_dir):
    return Path(data_dir) / "app" / "results"


def save(data_dir, res):
    assert _ID.fullmatch(res["match_id"]), "match_id inválido"
    d = _dir(data_dir); d.mkdir(parents=True, exist_ok=True)
    p = d / f"{res['match_id']}.json"; tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(res, ensure_ascii=False, default=str), encoding="utf8")
    os.replace(tmp, p)


def load(data_dir, match_id):
    if not _ID.fullmatch(str(match_id)):
        return None
    p = _dir(data_dir) / f"{match_id}.json"
    return conservative(json.loads(p.read_text(encoding="utf8"))) if p.exists() else None


def history(data_dir):
    """Resumen de cada partida guardada, la más reciente primero (por fecha del archivo original)."""
    d = _dir(data_dir)
    rows = []
    for p in d.glob("*.json") if d.exists() else []:
        try:
            r = conservative(json.loads(p.read_text(encoding="utf8")))
            rows.append(dict(match_id=r["match_id"], file=r["file"], status=r["status"], played_at=r.get("played_at"),
                             duration_ms=r["meta"].get("duration_ms"), mode=r["meta"].get("mode"),
                             my_result=r["meta"].get("my_result")))
        except Exception:  # un JSON dañado no tumba el historial
            rows.append(dict(match_id=p.stem, file=p.name, status="resultado_ilegible"))
    return sorted(rows, key=lambda r: (r.get("played_at") or "", r["file"]), reverse=True)
