"""Controles de una generación local antes de publicarla."""

from math import isfinite

from ..ingest.start_positions import TC_IDS
from . import aoe2techtree as tt, catalog as c, halfon

STAT_FIELDS = set((tt.DISPLAYED_STATS | tt.INTERNAL_STATS).values())
REQUIRED_MAPS = ("entities", "civs", "rules", "upgrade_techs", "substitutions", "objects",
                 "stats", "civ_texts", "modifiers", "source_checks")
SOURCE_CHECKS = ("internal_name", "cost", "invalid_values", "availability", "ids")


def _valid_key(ident):
    return isinstance(ident, str) and ident.isascii() and ident.isdecimal() and str(int(ident)) == ident


def _numeric(value):
    return type(value) in (int, float) and isfinite(value)


def run(catalog, previous=None):
    data = catalog.data
    findings = []

    def report(gate, problems=(), *, level="error", applicable=True):
        examples = sorted(problems)
        findings.append(dict(gate=gate, level=("not_applicable" if not applicable else level if examples else "ok"),
                             count=len(examples), examples=examples[:20]))

    if catalog.schema < c.EXTENDED_SCHEMA:
        report("schema4", applicable=False)
        return findings

    malformed = [key for key in REQUIRED_MAPS if not isinstance(data.get(key), dict)]
    if malformed:
        report("required_fields", malformed)
        return findings

    entities, objects, civs = (data[key] for key in ("entities", "objects", "civs"))
    source_checks = data["source_checks"]
    refs, required, availability, lines, values, unknown = [], [], [], [], [], []
    ids = list(source_checks.get("ids", ()))
    required.extend(f"source_checks/{field}" for field in SOURCE_CHECKS
                    if not isinstance(source_checks.get(field), list))

    def ref(kind, ident, path):
        if type(ident) is not int or str(ident) not in entities.get(kind, {}):
            refs.append(path)

    for kind, rows in entities.items():
        for ident, row in rows.items():
            path = f"{kind}/{ident}"
            if not _valid_key(ident):
                ids.append(path)
            fields = ("name", "name_source", "internal_name", "cost", "time_s")
            required.extend(f"{path}/{field}" for field in fields if field not in row)
            name, source = row.get("name"), row.get("name_source")
            if ((name is not None and (not isinstance(name, str) or not name.strip()
                                      or source not in (tt.SOURCE, "halfon")))
                    or (name is None and source is not None)):
                required.append(f"{path}/name_source")
            unknown.extend(f"{path}/{field}" for field in fields if row.get(field) is None)
            if (cost := row.get("cost")) is not None:
                if not isinstance(cost, dict) or set(cost) != {resource.lower() for resource in tt.RESOURCES}:
                    required.append(f"{path}/cost")
                elif any(not _numeric(value) or value < 0 for value in cost.values()):
                    values.append(f"{path}/cost")
            if (time := row.get("time_s")) is not None and (not _numeric(time) or time < 0):
                values.append(f"{path}/time_s")
            for target in row.get("upgrades_units", ()):
                ref("unit", target, f"{path}/upgrades_units/{target}")
                if str(data["upgrade_techs"].get(str(target), {}).get("id")) != ident:
                    refs.append(f"{path}/upgrades_units/{target}/reverse")
    ids.extend(f"object/{ident}/multiple_entity_kinds" for ident in entities["unit"].keys() & entities["building"].keys())
    for ident, row in objects.items():
        path = f"objects/{ident}"
        if not _valid_key(ident):
            ids.append(path)
        required.extend(f"{path}/{field}" for field in ("name", "internal_name", "class", "type",
                                                        "base_id", "category", "category_source") if field not in row)
        expected = halfon.classify(row)
        if type(row.get("class")) is not int or type(row.get("type")) is not int:
            required.append(f"{path}/class_or_type")
        if (row.get("category"), row.get("category_source")) != expected:
            required.append(f"{path}/category")
        unknown.extend(f"{path}/{field}" for field in ("name", "internal_name", "base_id") if row.get(field) is None)
        if expected[0] == "unknown":
            unknown.append(f"{path}/category")

    for civ, listed in civs.items():
        tree = data["rules"].get(civ, {})
        if set(listed) != set(c.KINDS):
            required.append(f"civs/{civ}")
        if civ not in data["rules"]:
            availability.append(f"{civ}/missing_tree")
        for kind, entries in listed.items():
            if len(entries) != len(set(entries)):
                ids.append(f"civs/{civ}/{kind}/duplicates")
            for ident in entries:
                ref(kind, ident, f"civs/{civ}/{kind}/{ident}")
                if tree.get(kind, {}).get(str(ident), {}).get("status") == "not_available":
                    availability.append(f"{civ}/{kind}/{ident}/not_available")
        if civ not in data["civ_texts"] or civ not in data["modifiers"]:
            required.append(f"{civ}/descriptions")
        if data["civ_texts"].get(civ) is None:
            unknown.append(f"{civ}/description")
    for section in ("rules", "substitutions", "civ_texts", "modifiers"):
        refs.extend(f"{section}/{civ}" for civ in data[section].keys() - civs.keys())

    for civ, tree in data["rules"].items():
        for kind, rows in tree.items():
            for ident, row in rows.items():
                path = f"rules/{civ}/{kind}/{ident}"
                if not _valid_key(ident):
                    ids.append(path)
                    continue
                ref(kind, int(ident), path)
                for field in ("age", "building", "status", "requires"):
                    if row.get(field) is None:
                        unknown.append(f"{path}/{field}")
                if row.get("building") is not None:
                    ref("building", row["building"], f"{path}/building")
                if req := row.get("requires"):
                    for target in req.get("any_of", (req.get("id"),)):
                        ref(req.get("kind"), target, f"{path}/requires")
                for field in ("line_from", "line_to"):
                    if field in row:
                        ref("unit", row[field], f"{path}/{field}")
                if row.get("upgrade_step") and row.get("status") in ("available", "requires_research"):
                    try:
                        valid = (kind == "unit" and (row.get("requires") or {}).get("kind") == "unit"
                                 and catalog.line_root(civ, int(ident)) is not None)
                    except (KeyError, TypeError):
                        valid = False
                    if not valid:
                        lines.append(path)
                if (row.get("status") in ("available", "requires_research")
                        and int(ident) not in civs.get(civ, {}).get(kind, ())):
                    availability.append(f"{civ}/{kind}/{ident}/not_listed")

    for ident, upgrade in data["upgrade_techs"].items():
        if not _valid_key(ident):
            ids.append(f"upgrade_techs/{ident}")
            continue
        ref("unit", int(ident), f"upgrade_techs/{ident}/unit")
        tech_id = upgrade.get("id")
        ref("tech", tech_id, f"upgrade_techs/{ident}/tech")
        if int(ident) not in entities["tech"].get(str(tech_id), {}).get("upgrades_units", ()):
            refs.append(f"upgrade_techs/{ident}/reverse")
    for civ, entries in data["substitutions"].items():
        for ident, row in entries.items():
            if not _valid_key(ident):
                ids.append(f"substitutions/{civ}/{ident}")
                continue
            ref("building", int(ident), f"substitutions/{civ}/{ident}")
            if not row.get("buildings"):
                required.append(f"substitutions/{civ}/{ident}/buildings")
            for target in row.get("buildings", ()):
                ref("building", target, f"substitutions/{civ}/{ident}/{target}")
            for tech in row.get("source", {}).get("techs", ()):
                ref("tech", tech, f"substitutions/{civ}/{ident}/tech/{tech}")

    if set(data["stats"]) != {"unit", "building"}:
        required.append("stats/kinds")
    for kind in ("unit", "building"):
        stats = data["stats"].get(kind, {})
        fields = STAT_FIELDS - ({"speed"} if kind == "building" else set())
        for ident in entities[kind].keys() | stats.keys():
            row = stats.get(ident, {})
            if not _valid_key(ident):
                ids.append(f"stats/{kind}/{ident}")
            else:
                ref(kind, int(ident), f"stats/{kind}/{ident}")
            unknown.extend(f"stats/{kind}/{ident}/{field}" for field in fields if row.get(field) is None)
            unknown.extend(f"stats/{kind}/{ident}/{field}" for field in row.keys() - fields)
    modifier_fields = {"civ", "scope", "kind", "resource", "values", "ages", "target_text", "targets",
                       "target_resolution", "source_text", "status", "executable"}
    for civ, rows in data["modifiers"].items():
        for index, row in enumerate(rows):
            path = f"modifiers/{civ}/{index}"
            required.extend(f"{path}/{field}" for field in modifier_fields - row.keys())
            if (row.get("civ") != civ or row.get("scope") not in ("civ", "team")
                    or row.get("executable") is not False or row.get("status") != "parsed_from_description"
                    or row.get("target_resolution") not in (("exact", "named_unit_only") if row.get("targets")
                                                            else ("unresolved",))):
                required.append(path)
            for target in row.get("targets", ()):
                ref(target.get("kind"), target.get("id"), f"{path}/target/{target}")

    missing = {kind: {ident for ident, row in rows.items() if not row.get("name")}
               for kind, rows in entities.items()}
    lost = []
    if previous is not None:
        for kind, rows in previous.data["entities"].items():
            lost.extend(f"{kind}/{ident}" for ident in missing[kind] if rows.get(ident, {}).get("name"))
            old_total, new_total = len(rows), len(entities[kind])
            old_missing = sum(not row.get("name") for row in rows.values())
            if old_total and new_total and len(missing[kind]) * old_total > old_missing * new_total:
                lost.append(f"{kind}/coverage")
    categories = {obj.get("category") for obj in objects.values()}
    coverage = sorted({"gold", "stone", "wood", "berries", "villager"} - categories)
    if not any(objects.get(str(ident), {}).get("category") == "building" for ident in TC_IDS):
        coverage.append("town_center")

    report("references", refs)
    report("ids", ids)
    report("required_fields", required)
    report("name_coverage_regression", lost, applicable=previous is not None)
    report("missing_names", (f"{kind}/{i}" for kind, rows in missing.items() for i in rows), level="warning")
    report("unit_lines", lines)
    report("availability_ids", source_checks.get("availability", ()))
    report("civ_availability", availability, level="warning")
    report("nonnegative_cost_time", values + source_checks.get("invalid_values", []))
    report("source_internal_names", source_checks.get("internal_name", ()))
    report("source_costs", source_checks.get("cost", ()), level="warning")
    report("category_coverage", coverage)
    report("unknown_fields", unknown, level="warning")
    changes = [] if previous is None else [
        f"{group}/{change}/{ident}" for group, items in c.diff(previous.data, data).items()
        for change in ("removed", "changed") for ident in items[change]]
    report("previous_changes", changes, level="ok", applicable=previous is not None)
    return findings
