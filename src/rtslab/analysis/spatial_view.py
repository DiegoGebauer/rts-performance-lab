"""Modelo JSON y página autónoma para el informe espacial experimental."""

import json
from pathlib import Path

from ..ingest import terrain as terrain_reader
from . import exposure, spatial, spatial_strategy, territory, threat

MAX_HTML_BYTES = 5_000_000


def analyze(report, orders, catalog, table, *, t_ms, dimension=None, footprint=True, cross_build=False,
            timeline=True, include_exposure=True) -> dict:
    """Composición de la fase 3 sobre el análisis espacial previo."""
    players = [row["number"] for row in report["players"]] if report["analysis"]["status"] == "ok" else []
    bases = {p: base["used"] for p, base in report["analysis"]["bases"].get("players", {}).items()}
    if dimension is None and report["resources"] is not None:
        dimension = report["resources"].get("map_size")

    def checked(row) -> dict:
        point = spatial.position((row.get("x"), row.get("y")))
        if point is not None and dimension is not None and max(point) > dimension:
            point = None
        x, y = point if point is not None else (None, None)
        copy: dict = dict(row, x=x, y=y)
        if "end" in row:
            end = spatial.position(row["end"])
            copy["end"] = end if end is not None and (dimension is None or max(end) <= dimension) else None
        return copy

    orders = [checked(r) for r in orders if r["player"] in players and r["t_ms"] <= t_ms]
    rows = []
    header_bases = report["analysis"]["bases"].get("source") == "header"
    for original in report["analysis"]["rows"]:
        if original["player"] not in players or original["t_ms"] > t_ms:
            continue
        row = checked(original)
        if row["x"] is None:
            row.update(zone="unknown", ratio=None, near_own_economy=None, near_rival_economy=None,
                       repeat_of_seq=None)
        d = row["distance_own"] if header_bases and row["x"] is not None else None
        row["near_initial_own_tc"] = None if d is None else d <= spatial.NEAR_TILES
        rows.append(row)
    for order in orders:
        if order["kind"] == "wall":
            p = order["player"]
            rival = next(q for q in players if p != q)
            _, _, ratio, zone = spatial._geometry(spatial.position((order["x"], order["y"])), bases[p], bases[rival])
            rows.append(dict(order, building_id=order["id"], role="wall", ratio=ratio, zone=zone,
                             near_own_economy=None, repeat_of_seq=None, evidence="estimated"))
    rows.sort(key=spatial.chronology)

    model = threat.build(orders, players, catalog, table, game_build=report["game_build"],
                         allow_cross_build=cross_build)
    hypothetical_orders = [dict(kind="building", player=p, id=79, t_ms=0, seq=-i, x=0, y=0)
                           for i, p in enumerate(players, 1)]
    model["comparison_sites"] = threat.build(
        [r for r in orders if r["kind"] == "tech"] + hypothetical_orders, players, catalog, table,
        game_build=report["game_build"], allow_cross_build=cross_build)["sites"]
    repetitions = {seq: site["seq"] for site in model["sites"] for seq in site["repeat_seqs"]}
    for row in rows:
        if row["seq"] in repetitions:
            row["repeat_of_seq"] = repetitions[row["seq"]]
    nomad = (report.get("extractor") or {}).get("start") == "nomad"
    index = exposure.InitialResources(report["resources"], {} if nomad else bases, players)
    strategy = spatial_strategy.analyze(orders, rows, model["sites"], index, bases, players, t_ms,
                                        footprint=footprint, timeline=timeline)
    pressure = {p: {k: v for k, v in signals.items() if k in ("gold_pressure", "stone_pressure")}
                for p, signals in strategy["hypotheses"].items()}
    return dict(threat=model, territory=territory.analyze(rows, players, t_ms, pressure=pressure),
                strategy=strategy, rows=rows, index=index,
                exposure=exposure.analyze_levels(model["sites"], rows, index, players, t_ms,
                                                 footprint=footprint) if include_exposure else None)


def build(report, phase, terrain, *, label_building, t_ms) -> dict:
    """Proyecta los datos por campos permitidos, con alias locales J1/J2."""
    players = report["players"] if len(report["players"]) == 2 else []
    aliases = {p["number"]: f"J{i}" for i, p in enumerate(players, 1)}
    resources = report["resources"]
    objects = [obj for obj in resources["objects"] if not obj.get("off_map")] if resources is not None else None
    zones = {r["seq"]: r for r in phase["territory"]["zones"]}
    rows = [
        dict(seq=r["seq"], time=r["t_ms"], player=aliases[r["player"]], building=r["building_id"],
             label=label_building(r["building_id"]), type=(threat.FAMILIES.get(r["building_id"]) or r["role"]),
             point=(r["x"], r["y"]) if r["x"] is not None and r["y"] is not None else None,
             end=r.get("end"), repeat_of_seq=r.get("repeat_of_seq"), zone=zones[r["seq"]]["zone_a"],
             zone_b=zones[r["seq"]]["zone_b"], disagreement=zones[r["seq"]]["disagreement"], evidence="observed")
        for r in phase["rows"]
    ]
    bases = []
    for p, base in report["analysis"]["bases"].get("players", {}).items():
        for kind in ("header", "estimated"):
            if base[kind] is not None:
                bases.append(dict(player=aliases[p], type=kind, point=base[kind],
                                  evidence="reconstructed" if kind == "header" else "estimated"))
    # El mapa consume el mismo índice territorial que la comparación Python.
    index = phase["index"]
    group_ids = {key: i for i, key in enumerate(index.groups)}
    resource_rows = [[ident, *point, index.groups[group]["type"], side, group_ids[group]]
                     for ident, (group, point, side) in index.members.items()]
    if objects is not None:
        resource_rows.extend([obj["instance_id"], obj["x"], obj["y"], "relic", None, None]
                             for obj in objects if obj["category"] == "relic")
    site_model = phase["threat"]
    sites = [dict(site, player=aliases[site["player"]]) for site in site_model["sites"]]
    strategy = phase["strategy"]
    land = None
    if terrain is not None:
        land = {k: terrain[k] for k in ("status", "reason", "dimension", "terrain", "elevation", "validation")}
        if terrain["status"] == "ok":
            land.update(evidence="reconstructed", probable_water=terrain_reader.probable_water(terrain, objects))
    return dict(
        version=3, t_ms=t_ms, game_build=report["game_build"],
        players=[dict(player=aliases[p["number"]], civ=p.get("civ")) for p in players],
        base_source=report["analysis"]["bases"].get("source"), bases=bases, orders=rows, sites=sites,
        terrain=land, map_size=(land["dimension"] if land else None) or (resources or {}).get("map_size"),
        comparison_sites=[dict(site, player=aliases[site["player"]]) for site in site_model["comparison_sites"]],
        resources=resource_rows if objects is not None else None,
        resource_fields=["instance_id", "x", "y", "type", "side", "group"],
        resource_groups=[dict(id=key, type=g["type"], side=g["territory"])
                         for key, g in index.groups.items()] if objects is not None else None,
        resource_reliability={kind: exposure.reliability(resources, kind) for kind in sorted(exposure.TYPES | {"relic"})},
        resource_evidence="reconstructed",
        range_info={k: site_model[k] for k in ("catalog_id", "warnings", "cross_build", "potential_effects_status")},
        timeline=[dict(row, player=aliases[row["player"]]) for row in strategy["timeline"]],
        hypotheses={aliases[p]: values for p, values in strategy["hypotheses"].items()},
        territory=dict(near_tiles=spatial.NEAR_TILES, home_ratio=spatial.HOME_RATIO, forward_ratio=spatial.FORWARD_RATIO,
                       comparable=phase["territory"]["comparable"], disagreements=phase["territory"]["disagreements"]),
    )


def render_html(model) -> str:
    source = Path(__file__).with_name("spatial_map.html").read_text(encoding="utf-8")
    payload = json.dumps(model, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    html = source.replace("<!-- SPATIAL_MODEL -->", payload, 1)
    if len(html.encode("utf-8")) > MAX_HTML_BYTES:
        raise ValueError("El HTML supera el límite de 5 MB. Elige un corte anterior con --until.")
    return html
