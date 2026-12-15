"""Compone y proyecta las salidas de los motores dentro del hijo aislado."""

from collections import defaultdict
from collections.abc import Callable
from pathlib import Path
from typing import Any

from rtslab.ingest import initial_objects
from rtslab.ingest.completeness import assess
from rtslab.knowledge import catalog as knowledge

from .catalogs import engine_catalog
from .engine_schemas import (
    ENGINE_OUTPUTS, Engine, EngineOutput, MapData, StoredProductionData, TacticalData,
)

Row = dict[str, Any]


def spatial_projection(path: Path, replay: Row, initial: Row, catalog: knowledge.Catalog | None,
                       *, reference_duel: bool = False) -> tuple[MapData, str | None, list[str]]:
    from rtslab.analysis import spatial, spatial_view, threat
    from rtslab.analysis.spatial_compose import phase_orders, report_data
    from rtslab.ingest import start_positions, terrain

    header = start_positions.read(path)
    report = report_data(replay, header, initial, catalog=catalog, reference_duel=reference_duel)
    land = terrain.read(path)
    terrain_data = ({k: land[k] for k in ("dimension", "terrain", "elevation", "evidence")}
                    if land["status"] == "ok" else None)
    cutoff = replay["meta"]["duration_ms"]
    phase = spatial_view.analyze(report, phase_orders(replay, catalog), catalog, threat.load_table(),
                                 t_ms=cutoff, dimension=land["dimension"], timeline=False, include_exposure=False)
    analysis = report["analysis"]
    bases = analysis["bases"].get("players", {})
    resource_map = report["resources"]
    if bases:
        centers = {p: row["header"] for p, row in bases.items() if row["header"] is not None}
    else:
        centers = (initial_objects.town_centers(resource_map["objects"]) if resource_map is not None
                   else header["positions"])
    towns = [dict(player=p, point=spatial.position(point), evidence="reconstructed")
             for p, point in sorted(centers.items()) if spatial.position(point) is not None]
    constructions = None
    forts = None
    if analysis["status"] == "ok":
        constructions = [
            dict(seq=r["seq"], t_ms=r["t_ms"], player=r["player"], building_id=r["building_id"],
                 point=spatial.position((r["x"], r["y"])), end=r.get("end"), evidence="observed")
            for r in phase["rows"]
        ]
        forts = []
        for site in phase["threat"]["sites"]:
            if site["family"] not in threat.FORTIFICATIONS:
                continue
            nominal = site["nominal"]
            forts.append(dict(
                **{k: site[k] for k in ("seq", "t_ms", "player", "building_id", "point", "repeat_seqs", "evidence")},
                nominal=dict(range=nominal["range"], min_range=nominal["min_range"], evidence="observed")
                if nominal["status"] == "source" else None,
            ))
    resources = None
    if resource_map is not None:
        index = phase["index"]
        resources = [
            dict(type=index.groups[group]["type"], point=point, side=None if side == "unknown" else side,
                 side_evidence="unknown" if side in ("unknown", None) else "estimated", evidence="reconstructed")
            for group, point, side in index.members.values()
        ]
        resources.extend(dict(type="relic", point=(obj["x"], obj["y"]), side=None,
                              side_evidence="unknown", evidence="reconstructed")
                         for obj in resource_map["objects"] if obj["category"] == "relic" and not obj.get("off_map"))
    data = MapData.model_validate(dict(terrain=terrain_data, town_centers=towns or None, constructions=constructions,
                                       fortifications=forts, initial_resources=resources))
    limitations = ["effective_range_unknown", "initial_resources_only"]
    if terrain_data is None:
        limitations.append("terrain_unavailable")
    if not towns:
        limitations.append("town_centers_unavailable")
    if constructions is None:
        limitations.append("constructions_unavailable")
    reason = "map_unavailable" if all(value is None for _, value in data) else None
    return data, reason, limitations


def tactical_projection(path: Path, replay: Row, initial: Row, catalog: knowledge.Catalog | None,
                        *, reference_duel: bool = False) -> tuple[TacticalData, str | None, list[str]]:
    from rtslab.analysis import spatial, tactical, threat
    from rtslab.ingest import start_positions, unit_commands

    if initial["status"] != "ok":
        initial = dict(initial, positions=start_positions.read(path)["positions"])
    report = tactical.build(replay, unit_commands.read(path), initial, catalog,
                            reference_duel=reference_duel, threat_table=threat.load_table())
    if report["state"] != "ok":
        return TacticalData(), report["reason"], []

    destinations = []
    players = {p["number"] for p in report["players"]}
    radius = tactical.Options().radius
    for order in report["orders"]:
        near = order["nearest_enemy_building"]
        near_building = None
        if near is not None and near["distance"] <= radius:
            near_building = dict(seq=near["seq"], initial_town_center=near.get("initial_tc", False),
                                 building_id=near["building_id"], distance_tiles=near["distance"],
                                 evidence="estimated")
        target = report["entities"].get(order["target_id"])
        initial_tc = None
        if target is not None:
            initial_owner = target.get("initial_owner", {}).get("value")
            initial_tc = (target.get("initial_type") in spatial.TC_IDS
                          and initial_owner in players and initial_owner != order["player"])
        destinations.append(dict(
            {k: order[k] for k in ("seq", "t_ms", "player", "action", "point", "group", "evidence",
                                  "target_id", "target_class", "signals")},
            near_building=near_building, targets_initial_town_center=initial_tc,
        ))
    contact = [dict({k: r[k] for k in ("id", "type", "claim", "player", "start_ms", "end_ms",
                                       "point", "order_seqs", "evidence", "supporting", "contradicting", "zone")},
                    targets=[dict(id=t["id"], target_class=t["classification"]) for t in r["target"]],
                    seq=r["order_seqs"][0], t_ms=r["start_ms"])
               for r in report["variants"][tactical.CONTACT_SIGNAL]["events"]]
    hypotheses = sorted((r for r in report["events"] if r["claim"] == "hypothesis"),
                        key=lambda r: (r["start_ms"], r["end_ms"], r["player"], r["type"]))
    windows = [
        dict({k: r[k] for k in ("id", "type", "claim", "validation", "player", "start_ms", "end_ms",
                                "point", "zone", "order_seqs", "supporting", "contradicting", "evidence")},
             seq=r["order_seqs"][0], t_ms=r["start_ms"], related_seqs=r.get("related_seqs", []),
             related_player=r.get("related_player"))
        for r in hypotheses
    ]
    suggestions = [
        dict({k: r[k] for k in ("id", "rank", "claim", "t_ms", "point", "players", "from_ms", "to_ms",
                                "order_seqs", "reasons", "evidence")}, seq=int(r["id"].removeprefix("review-")))
        for r in sorted(report["review_moments"], key=lambda r: r["rank"])[:5]
    ]
    groups = []
    for group in report["groups"]:
        members = []
        for ident in group["members"]:
            entity = report["entities"][ident]
            family, classification = entity["family"], entity["class"]
            kind = classification["value"] if classification["value"] != "unknown" else None
            members.append(dict(instance_id=ident, selection_class=kind, family_id=family["value"],
                                evidence=classification["evidence"] if kind is not None else "unknown",
                                family_evidence=family["evidence"] if family["value"] is not None else "unknown"))
        groups.append(dict(group, members=members))
    data = TacticalData.model_validate(dict(destinations=destinations, contact=contact,
                                             review_suggestions=suggestions, groups=groups, windows=windows))
    limitations = [*tactical.LIMITATIONS, "heuristic_association"]
    if windows:
        limitations.append("windows_are_hypotheses")
    return data, None, limitations


def _count(row: Row) -> Row:
    return {k: row[k] for k in ("value", "evidence")}


def _production_series(rows: list[Row], project: Callable[[Row], Row]) -> list[Row]:
    """Retiene cada cambio del motor con su tiempo original."""
    points: dict[int, list[Row]] = defaultdict(list)
    previous: dict[int, Row] = {}
    for row in rows:
        player = row["player"]
        values = project(row)
        if values != previous.get(player):
            points[player].append(dict(t_ms=row["t_ms"], **values))
            previous[player] = values
    return [dict(player=player, points=series) for player, series in sorted(points.items())]


def _ordered_point(row: Row) -> Row:
    return {group: {key: _count(values[key]) for key in ("ordered", "ordered_max")}
            for group, values in row["groups"].items()}


def _estimate_point(row: Row) -> Row:
    return dict({group: _count(values["estimated"]) for group, values in row["groups"].items()},
                reliability=row["reliability"])


def _lower_bound_point(row: Row) -> Row:
    return {key: dict(_count(row[f"lower_bound_{key}"]), guaranteed=False) for key in ("units", "villagers")}


def production_projection(path: Path, replay: Row, initial: Row, catalog: knowledge.Catalog | None,
                          *, reference_duel: bool = False) -> tuple[StoredProductionData, str | None, list[str]]:
    """Game State admite equipos y duelos con las mismas reglas."""
    from rtslab.analysis import game_state_v4, production_summary
    from rtslab.ingest import queue_commands

    civs = {p["number"]: p["civ"] for p in replay["players"] if p.get("civ") is not None}
    state = game_state_v4.build(replay, catalog, initial, commands=queue_commands.read(path), civs=civs)
    by_building: dict[int, list[Row]] = defaultdict(list)
    for order in state["orders"]:
        projected = {k: order[k] for k in ("seq", "t_ms", "kind", "id", "ordered_id", "amount", "evidence")}
        for ident in order["building_ids"]:
            by_building[ident].append(projected)
    producers = [
        dict(instance_id=q["instance_id"], building_id=q["building_type"],
             player=q["player"] if q["player"] in state["players"] else None,
             orders=by_building[q["instance_id"]], evidence="reconstructed")
        for q in state["queues"] if q["instance_id"] in by_building
    ]
    rows = state["production"]
    data = StoredProductionData.model_validate(dict(
        cancel_slots=state["algorithm"]["rules"]["cancel_slots"],
        producers=producers or None,  # Sin productor identificado no equivale a «ninguno».
        ordered=_production_series(rows, _ordered_point) or None,
        estimates=_production_series(rows, _estimate_point) or None,
        lower_bounds=_production_series(rows, _lower_bound_point) or None,
        population_capacity=_production_series(rows, lambda row: _count(row["population_capacity"])) or None,
        **production_summary.summarize(state),
    ))
    return data, None, [*state["warnings"], "retrospective_bounds"]


def compute_engine(engine: Engine, replay: Row, path: Path, catalog_dir: Path,
                   *, reference_duel: bool = False) -> EngineOutput:
    meta = replay["meta"]
    model = ENGINE_OUTPUTS[engine]
    if assess(meta).state != "complete":
        return model.model_validate(dict(status="unsupported", reason="incomplete_match", start=None,
                                         catalog_id=None, limitations=[], data=None))
    build = meta.get("game_build")
    catalog = engine_catalog(engine, build, catalog_dir)
    categories = catalog.spatial_categories() if catalog is not None and engine == "spatial" else None
    initial = initial_objects.read(path, categories)
    start = initial.get("start") if initial["status"] == "ok" else None
    project = {"spatial": spatial_projection, "tactical": tactical_projection, "production": production_projection}
    data, reason, limitations = project[engine](path, replay, initial, catalog, reference_duel=reference_duel)
    if catalog is None:
        limitations.insert(0, "catalog_unavailable")
    return model.model_validate(dict(status="unsupported" if reason is not None else "ok", reason=reason,
                                     start=start, catalog_id=catalog.id if catalog is not None else None,
                                     limitations=limitations, data=data if reason is None else None))
