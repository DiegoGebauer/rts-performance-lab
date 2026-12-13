"""Contrasta la geometría de la fase 3 espacial con los exports de SAGE."""

import argparse
from collections import defaultdict
from copy import deepcopy
from importlib.metadata import version
import io
import json
import math
from pathlib import Path
import platform
import re
from shutil import copyfileobj
import sys
from tempfile import TemporaryFile
from time import perf_counter
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.analysis import exposure, resources, spatial, spatial_view, threat
from rtslab.events.parse import parse_replay
from rtslab.ingest import initial_objects, start_positions, terrain
from rtslab.knowledge import catalog as knowledge

if __package__:
    from .spatial_report import ROOT, output_path, phase_orders, report_data, write_new
    from .validate_spatial_sage import _fraction, _private_data, _sha256, inside
else:
    from spatial_report import ROOT, output_path, phase_orders, report_data, write_new
    from validate_spatial_sage import _fraction, _private_data, _sha256, inside

BUILDING_COLUMNS = ["sage:windowId", "sage:modelType", "id", "masterId", "ownerId", "worldX", "worldY", "built"]
PHASE_GATES = dict(terrain=0.99, elevation=0.99, fortifications=0.95, jaccard=0.95, max_seconds=5)
DEVELOPMENT = "01328"
SAGE_BUILD = 175278


def _inputs(sage):
    exports = inside(sage / "export60", sage)
    recordings = inside(sage / "aoe2rec", sage)
    for folder in sorted(exports.iterdir()):
        prefix = folder.name
        if not re.fullmatch(r"[0-9]{3,6}", prefix):
            continue
        archive = inside(folder / "export60_parquet.zip", sage)
        candidates = sorted(path for path in recordings.glob("*.aoe2record")
                            if re.search(rf"(?<!\d){prefix}(?!\d)", path.stem))
        if len(candidates) != 1:
            raise ValueError(f"{prefix} requiere exactamente una grabación de SAGE.")
        yield prefix, archive, inside(candidates[0], sage)


def terrain_comparison(extracted, tiles, dimension):
    expected = {}
    for row in tiles:
        x, y = row["x"], row["y"]
        if type(x) is not int or type(y) is not int or not (0 <= x < dimension and 0 <= y < dimension):
            raise ValueError("Coordenada no válida en map.parquet.")
        cell = y * dimension + x
        if cell in expected:
            raise ValueError("Casilla duplicada en map.parquet.")
        expected[cell] = row["terrainType"], row["elevationLevel"]
    if len(expected) != dimension**2:
        raise ValueError("Cuadrícula de referencia incompleta.")
    dimension_match = extracted["dimension"] == dimension
    comparable = dimension_match and extracted["status"] == "ok"
    result: dict = dict(reference_dimension=dimension, dimension=extracted["dimension"], dimension_match=dimension_match,
                        status=extracted["status"], reason=extracted["reason"], cells=len(expected))
    for col, field in enumerate(("terrain", "elevation")):
        matches = sum(extracted[field][i] == pair[col] for i, pair in expected.items()) if comparable else None
        result[field] = dict(matches=matches, rate=_fraction(matches, len(expected)) if matches is not None else None)
    return result


def _sage_data(archive, pq, pc, bases):
    with ZipFile(archive) as zipped:
        tiles = pq.read_table(io.BytesIO(zipped.read("map.parquet")),
                              columns=["x", "y", "terrainType", "elevationLevel"]).to_pylist()
        settings = pq.read_table(io.BytesIO(zipped.read("settings.parquet")), columns=["mapWidth"])
        widths = {n for n in settings.column(0).to_pylist() if type(n) is int}
        if len(widths) != 1 or min(widths) <= 0:
            raise ValueError("Dimensión de referencia desconocida o ambigua.")
        with zipped.open("entities.parquet") as source, TemporaryFile() as stream:
            copyfileobj(source, stream)
            stream.seek(0)
            parquet = pq.ParquetFile(stream)
            creation = "sage:creationTime"
            columns = BUILDING_COLUMNS + ([creation] if creation in parquet.schema.names else [])
            records = (row for batch in parquet.iter_batches(columns=columns)
                       for row in batch.filter(pc.equal(batch.column(1), "BuildingEntity")).to_pylist())
            buildings = reference_fortifications(records, bases)
    return tiles, widths.pop(), buildings


def reference_fortifications(records, bases):
    entities: dict = {}
    for row in records:
        owner = row["ownerId"]
        family = threat.FAMILIES.get(row["masterId"])
        point = spatial.position((row["worldX"], row["worldY"]))
        if owner not in bases or family is None or point is None or row["sage:windowId"] is None:
            continue
        # Un Town Center en obra es una entidad que al terminar se sustituye por otra en el mismo punto.
        key = owner, family, tuple(point)
        window = row["sage:windowId"]
        built = row["built"] is True or row["built"] == 1
        initial = family == "town_center" and (row.get("sage:creationTime") == 0 or (
            row.get("sage:creationTime") is None and row["built"] is not None and built
            and spatial.distance(point, bases[owner]) == 0))
        previous = entities.get(key)
        done = built or (previous is not None and previous["built"])
        if previous is None or window < previous["window"]:
            entities[key] = dict(player=owner, family=family, point=point, window=window, built=done, initial=initial)
        else:
            previous["built"] = done
            previous["initial"] |= initial
    return list(entities.values())


def match_fortifications(sites, entities):
    """Una pareja por orden y por entidad. Las terminadas tienen prioridad."""
    entities = [ref for ref in entities if not ref["initial"]]
    edges = []
    for site in sites:
        candidates = [(d, j) for j, ref in enumerate(entities)
                      if (site["player"], site["family"]) == (ref["player"], ref["family"])
                      and (d := spatial.distance(site["point"], ref["point"])) is not None and d <= 1.5]
        edges.append([j for _, j in sorted(candidates)])
    inverse: dict = defaultdict(list)
    for i, links in enumerate(edges):
        for j in links:
            inverse[j].append(i)
    pairs: dict = {}

    def augment(j, seen):
        for i in sorted(inverse[j], key=lambda i: math.dist(sites[i]["point"], entities[j]["point"])):
            if i in seen:
                continue
            seen.add(i)
            if i not in pairs or augment(pairs[i], seen):
                pairs[i] = j
                return True
        return False

    for j in sorted(range(len(entities)), key=lambda j: not entities[j]["built"]):
        augment(j, set())
    return [(sites[i], entities[j]) for i, j in sorted(pairs.items())]


def placement_comparison(sites, entities, index, t_ms) -> dict:
    fortifications = [entity for entity in entities if not entity["initial"] and entity["built"]]
    pairs = match_fortifications(sites, entities)
    finished = [(site, entity) for site, entity in pairs if entity["built"]]
    fort_matched = len(finished)
    n_orders = sum(1 + site["repetitions"] for site in sites)
    geometry = {}
    for level in ("nominal", "potential"):
        intersections, unions, eligible, per_site = 0, 0, 0, []
        for site, entity in finished:
            a = index.covered(threat.area_at(site, t_ms, level, footprint=True))
            b = index.covered(threat.area_at(dict(site, point=entity["point"]), t_ms, level, footprint=True))
            if a is None or b is None:
                continue
            eligible += 1
            intersection, union = len(a & b), len(a | b)
            intersections += intersection
            unions += union
            per_site.append(dict(seq=site["seq"], family=site["family"], jaccard=_fraction(intersection, union),
                                 intersection=intersection, union=union))
        geometry[level] = dict(eligible=eligible, intersection=intersections, union=unions,
                               jaccard=_fraction(intersections, unions), sites=per_site)
    return dict(fortifications=dict(n=len(fortifications), matched=fort_matched,
                                    coverage=_fraction(fort_matched, len(fortifications)),
                                    families={family: dict(
                                        n=sum(entity["family"] == family for entity in fortifications),
                                        matched=sum(entity["family"] == family for _, entity in finished))
                                              for family in sorted(set(threat.FAMILIES.values()))}),
                initial_town_centers=sum(entity["initial"] for entity in entities),
                ordered_sites=len(sites), realized=len(pairs), completed=len(finished),
                realized_fraction=_fraction(len(pairs), len(sites)),
                completed_fraction=_fraction(len(finished), len(sites)),
                issued_orders=n_orders, orders_proxy=dict(realized_fraction=_fraction(len(pairs), n_orders),
                                                          completed_fraction=_fraction(len(finished), n_orders)),
                geometry=geometry)


def _gate(value, *, minimum=None, maximum=None):
    if value is None:
        return "unknown"
    if (minimum is not None and value < minimum) or (maximum is not None and value > maximum):
        return "fail"
    return "pass"


def _phase_verdict(evaluations) -> dict:
    matches = list(evaluations)
    terrain_status = [
        "fail" if not m["terrain"]["dimension_match"] or m["terrain"]["status"] != "ok" else
        _gate(m["terrain"][field]["rate"], minimum=PHASE_GATES[field])
        for m in matches for field in ("terrain", "elevation")
    ]
    placements = [m["placements"] for m in matches]
    forts = _fraction(sum(v["fortifications"]["matched"] for v in placements),
                      sum(v["fortifications"]["n"] for v in placements))
    geometry = {level: _fraction(sum(v["geometry"][level]["intersection"] for v in placements),
                                 sum(v["geometry"][level]["union"] for v in placements))
                for level in ("nominal", "potential")}
    return dict(
        terrain="fail" if "fail" in terrain_status else
        "pass" if len(matches) == 9 and all(s == "pass" for s in terrain_status) else "unknown",
        fortifications=_gate(forts, minimum=PHASE_GATES["fortifications"]), fortification_coverage=forts,
        jaccard={level: _gate(value, minimum=PHASE_GATES["jaccard"]) for level, value in geometry.items()},
        jaccard_values=geometry,
        runtime=_gate(max((m["analysis_seconds"] for m in matches), default=None), maximum=PHASE_GATES["max_seconds"]),
    )


def _evaluate_phase(prefix, archive, recording, catalog, table, pq, pc, read_reference):
    initial, sage_bases = read_reference(archive, pq, pc)
    tiles, dimension, entities = _sage_data(archive, pq, pc, sage_bases)
    land = terrain.read(recording)
    extracted = initial_objects.read(recording)
    replay = parse_replay(recording)
    if not replay["meta"]["usable"]:
        raise ValueError(f"{prefix} requiere una grabación utilizable.")
    if (len(sage_bases) != 2 or any(p is None for p in sage_bases.values())
            or set(sage_bases) != {r["number"] for r in replay["players"]}):
        raise ValueError(f"{prefix} requiere un duelo con dos bases de referencia.")
    header = start_positions.read(recording)
    duration = replay["meta"]["duration_ms"]
    started = perf_counter()
    report = report_data(replay, header, extracted, reference_duel=True)
    build = report["game_build"] or SAGE_BUILD
    report["game_build"] = build
    orders = phase_orders(replay, catalog)
    phase = spatial_view.analyze(report, orders, catalog, table, t_ms=duration, dimension=land["dimension"],
                                 cross_build=True)
    seconds = perf_counter() - started
    # La posición del objeto inicial queda fija en los dos miembros de cada comparación.
    reference_map = resources.build(initial, sage_bases, (), players=sage_bases)
    reference = exposure.InitialResources(reference_map, sage_bases, sorted(sage_bases))
    placements = placement_comparison(phase["threat"]["sites"], entities, reference, duration)
    sensitivity = {}
    for offset in ("zero", "table", "plus_one"):
        if offset == "table":
            signals = phase["strategy"]["hypotheses"]
        else:
            alternate = deepcopy(table)
            for config in alternate.values():
                footprint = config.get("footprints", {}).get("half_side", {})
                for family, h in footprint.items():
                    if h is not None:
                        footprint[family] = 0 if offset == "zero" else h + 1
            signals = spatial_view.analyze(report, orders, catalog, alternate, t_ms=duration,
                                           dimension=land["dimension"], cross_build=True, timeline=False,
                                           include_exposure=False)["strategy"]["hypotheses"]
        sensitivity[offset] = {f"J{i}": {name: h["status"] for name, h in hypotheses.items()}
                               for i, hypotheses in enumerate(signals.values(), 1)}
    return dict(terrain=terrain_comparison(land, tiles, dimension), placements=placements,
                analysis_seconds=seconds, game_build=build, catalog_build=phase["threat"]["catalog_build"],
                cross_build=phase["threat"]["cross_build"], effect_warnings=phase["threat"]["warnings"],
                territory=dict(comparable=phase["territory"]["comparable"],
                               disagreements=len(phase["territory"]["disagreements"])),
                hypothesis_sensitivity=sensitivity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sage-dir", type=Path, default=ROOT / "data" / "external" / "sage")
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        sage = args.sage_dir.resolve()
        if _private_data(sage):
            raise ValueError("--sage-dir apunta a una carpeta privada de data/.")
        out = output_path(args.out)
        catalog = knowledge.load_folder(args.catalog)
        if catalog.schema != knowledge.EXTENDED_SCHEMA:
            raise ValueError("--catalog requiere el esquema 4.")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq

    if __package__:
        from .validate_resources_sage import _read_reference
    else:
        from validate_resources_sage import _read_reference

    inputs, matches = {}, {}
    table = threat.load_table()
    try:
        for prefix, archive, recording in _inputs(sage):
            finer = inside(sage / "export1s" / prefix / "export1s_parquet.zip", sage)
            one_second = finer.is_file()
            source = finer if one_second else archive
            inputs[prefix] = dict(export=_sha256(source), recording=_sha256(recording),
                                  resolution_s=1 if one_second else 60)
            matches[prefix] = _evaluate_phase(prefix, source, recording, catalog, table, pq, pc, _read_reference)
        evaluations = [match for prefix, match in matches.items() if prefix != DEVELOPMENT]
        result = dict(versions=dict(python=platform.python_version(), pyarrow=pa.__version__, mgz=version("mgz"),
                                    phase=3, catalog=catalog.id, thresholds=spatial.thresholds()),
                      validation_thresholds=PHASE_GATES, completeness_scope="sampled_sage_windows",
                      inputs=inputs, development=matches.get(DEVELOPMENT),
                      evaluation={p: match for p, match in matches.items() if p != DEVELOPMENT},
                      n_evaluations=len(evaluations), verdict=_phase_verdict(evaluations))
        write_new(out, json.dumps(result, allow_nan=False, indent=2) + "\n")
    except OSError:
        parser.exit(1, "No se pudo leer una entrada de SAGE o crear la salida. Comprueba que la salida no exista.\n")
    except (ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
