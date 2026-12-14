"""Abre el laboratorio táctico experimental para una grabación terminada."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtslab.analysis import tactical, threat
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, start_positions, unit_commands

if __package__:
    from .spatial_report import _parse_clock, output_path, select_catalog, write_new
else:
    from spatial_report import _parse_clock, output_path, select_catalog, write_new

TEMPLATE = ROOT / "src" / "rtslab" / "analysis" / "tactical_map.html"


def render_html(report):
    payload = json.dumps(report, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    for char, escaped in (("<", r"\u003c"), (">", r"\u003e"), ("&", r"\u0026")):
        payload = payload.replace(char, escaped)
    return TEMPLATE.read_text(encoding="utf-8").replace("__TACTICAL_JSON__", payload, 1)


def summarize(report):
    if report["state"] != "ok":
        reasons = {"not_duel": "Se requiere un duelo 1v1 confirmado.",
                   "base_unknown": "Se requieren las dos bases.",
                   "command_stream_unavailable": "No se pudo alinear el lector de comandos."}
        return reasons.get(report["reason"], "La grabación no admite el análisis táctico.")
    cov = report["coverage"]
    lines = [f'Laboratorio táctico experimental · algoritmo {report["algorithm_version"]}']
    if not report["header_validated"] or report["initial_validation"] != "sage_67_2":
        lines.append("Aviso. El formato de guardado o la extracción de objetos iniciales carecen de verificación.")
    lines.extend(f"{p.get('civilization') or 'Civilización desconocida'} · J{i}"
                 for i, p in enumerate(report["players"], 1))
    lines.append(f'{cov["military_orders"]} órdenes seleccionadas · {len(report["episodes"])} episodios candidatos '
                 f'· {len(report["moments"])} momentos.')
    names = {p["number"]: f"J{i}" for i, p in enumerate(report["players"], 1)}
    reasons = {
        "first_identified_target": "Primer objetivo rival", "new_target_category": "Nueva categoría de objetivo",
        "resumed_after_pause": "Reanudación tras una pausa", "target_area_shift": "Cambio de zona del objetivo",
        "group_joined": "Incorporación de un grupo", "approach_without_target": "Acercamiento sin objetivo rival",
        "rival_orders_nearby": "Órdenes rivales cercanas", "fortification_ordered": "Fortificación cercana ordenada",
        "production_change_nearby": "Cambio cercano de cola o línea pedida",
    }
    principal = sorted((r for r in report["review_moments"] if r["rank"] <= report["review"]["suggestions"]),
                       key=lambda r: r["rank"])
    lines.append(f"Sugerencias de revisión ({len(principal)})")
    for point in principal:
        minutes, seconds = divmod(point["t_ms"] // 1000, 60)
        lines.append(f'{minutes:02d}:{seconds:02d} · {" / ".join(names[p] for p in point["players"])} '
                     f'· {", ".join(reasons[r] for r in point["reasons"])}')
    for name, variant in report["variants"].items():
        c = variant["comparison"]
        validation = report["contact"]["validation"]
        evidence = (f'muestra independiente, precisión {validation["precision"]:.0%}, recall {validation["recall"]:.0%}'
                    if validation["status"] == "independent_sample" else "sin validar para esta configuración")
        lines.append(f'{name} ({evidence}) · órdenes vigentes {c["baseline"]}, '
                     f'variante {c["variant"]}, comunes {c["shared_orders"]}, '
                     f'solo vigentes {c["baseline_only_orders"]}, solo variante {c["variant_only_orders"]}.')
    lines.append(f'{cov["reused_selections"]} selecciones reutilizadas · '
                 f'{cov["unrecovered_selections"]} sin recuperar · '
                 f'{cov["orders_with_unknown_class"]} órdenes con clase desconocida.')
    layouts = ", ".join(f"{action} {count}" for action, count in cov["layout_mismatch"].items()) or "ninguno detectado"
    lines.append(f"Formatos no reconocidos ({layouts}).")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--catalog", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--until", type=_parse_clock)
    parser.add_argument("--algorithm", type=int, choices=(2, 3), default=2)
    args = parser.parse_args()
    try:
        targets = {kind: output_path(path) for kind, path in (("html", args.html), ("json", args.json)) if path}
        if len(set(targets.values())) != len(targets) or any(path.exists() for path in targets.values()):
            parser.exit(1, "Indica archivos nuevos y distintos para las salidas.\n")
        replay = parse_replay(args.recording)
        if not replay["meta"]["usable"] or not replay["meta"]["end_confirmed"]:
            parser.exit(1, "Se requiere una grabación utilizable con final confirmado.\n")
        catalog, warning = select_catalog(replay["meta"].get("game_build"), args.catalog) if args.catalog else (None, None)
        if warning:
            print(warning, file=sys.stderr)
        initial = initial_objects.read(args.recording)
        if initial["status"] != "ok":
            initial["positions"] = start_positions.read(args.recording)["positions"]
        report = tactical.build(replay, unit_commands.read(args.recording), initial, catalog,
                                options=tactical.Options(entity_rules=args.algorithm - 1),
                                until=args.until, threat_table=threat.load_table())
        print(summarize(report))
        if report["state"] != "ok":
            parser.exit(1)
        if "html" in targets:
            write_new(targets["html"], render_html(report))
        if "json" in targets:
            write_new(targets["json"], json.dumps(report, ensure_ascii=False, sort_keys=True, allow_nan=False, indent=2) + "\n")
    except OSError:
        parser.exit(1, "No se pudo leer la entrada o crear una salida nueva.\n")
    except ValueError:
        parser.exit(1, "La entrada o la ubicación de la salida es inválida.\n")


if __name__ == "__main__":
    main()
