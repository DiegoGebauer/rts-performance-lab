"""Persistencia CSV (stdlib). Parquet queda para cuando el volumen lo justifique (ver docs/data_schema.md)."""
import csv, json
from pathlib import Path


def write_csv(path, rows):
    rows = list(rows)
    if not rows:
        return
    cols = list(dict.fromkeys(k for r in rows for k in r))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, cols); w.writeheader()
        for r in rows:
            w.writerow({k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()})
