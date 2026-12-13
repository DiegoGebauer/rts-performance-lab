"""Ensambla el esquema 4 sobre la normalización del esquema 3."""

from pathlib import Path

from . import aoe2techtree as tt, bonuses, halfon, requirements
from .catalog import EXTENDED_SCHEMA, read_json, sha256

IMPORTER_VERSION = "1"
STRINGS = "data/locales/en/strings.json"


def _source_checks(raw, supplemental, entities):
    names, costs, invalid_values, invalid_availability, invalid_ids = [], [], [], [], []
    for kind, (key, time_key) in tt.FIELDS.items():
        secondary = supplemental["techs" if kind == "tech" else "units_buildings"]
        primary = raw["data"][key]
        if kind == "tech":
            upgrades = raw["data"]["unit_upgrades"].items()
            rows = [*primary.items(), *((str(row["ID"]), row) for _, row in upgrades)]
            invalid_ids.extend(f"upgrade_techs/{target}/ID" for target, row in upgrades
                               if type(row["ID"]) is not int or row["ID"] < 0)
        else:
            rows = primary.items()
        for ident, row in rows:
            match = secondary.get(ident)
            if match is not None:
                if row.get("internal_name") != match.get("name"):
                    names.append(f"{kind}/{ident}")
                cost = match.get("cost")
                left, right = tt._cost(row.get("Cost")), tt._cost({k.title(): v for k, v in cost.items()}) if cost else None
                if left != right:
                    costs.append(f"{kind}/{ident}")
            value = row.get(time_key)
            if value is not None and (type(value) not in (int, float) or value < 0):
                invalid_values.append(f"{kind}/{ident}/{time_key}")
            if any(type(v) not in (int, float) or v < 0 for v in (row.get("Cost") or {}).values()):
                invalid_values.append(f"{kind}/{ident}/Cost")
        for civ, row in raw["civs"].items():
            listed = row.get(key)
            if (not isinstance(listed, list) or any(type(i) is not int or i < 0 for i in listed)
                    or len(set(listed)) != len(listed)):
                invalid_availability.append(f"{civ}/{kind}")
        for ident, entity in entities[kind].items():
            alternative = secondary.get(ident, {}).get("localised_name") or None
            primary_name = entity["name"] or None
            entity["name"] = primary_name or alternative
            entity["name_source"] = tt.SOURCE if primary_name else "halfon" if alternative else None
            if primary_name and alternative and primary_name != alternative:
                entity["name_alt"] = alternative
    return dict(internal_name=sorted(set(names)), cost=sorted(set(costs)),
                invalid_values=sorted(invalid_values), availability=sorted(invalid_availability),
                ids=sorted(invalid_ids))


def build(src, halfon_src, game_build, entry) -> tuple[dict, dict]:
    root = Path(src) / "data"
    raw = read_json(root / "data.json")
    strings_file = Path(src) / STRINGS
    strings = read_json(strings_file)
    supplemental = halfon.read(halfon_src)
    data, warnings = tt.normalize(root, game_build, raw, read_json)
    requirements.repair(data["rules"])
    entities = data["entities"]
    checks = _source_checks(raw, supplemental, entities)
    civ_texts = {civ: strings.get(str(row.get("help_string_id"))) for civ, row in raw["civs"].items()}
    modifiers, descriptions, coverage = bonuses.extract(civ_texts, entities)
    data.update(schema=EXTENDED_SCHEMA, objects=halfon.objects(supplemental, entities), stats=tt.base_stats(raw),
                civ_texts=civ_texts, modifiers=modifiers, bonus_lines=descriptions, bonus_coverage=coverage,
                source_checks=checks)
    provenance: dict = tt.provenance(src, entry["commit"], warnings)
    provenance["files"][STRINGS] = sha256(strings_file.read_bytes())
    source_a = {key: provenance[key] for key in ("repo", "commit", "license_note", "files")}
    provenance.update(sources={tt.SOURCE: source_a,
                               "halfon": halfon.provenance(halfon_src, entry["supplemental"]["halfon"])},
                      importer_version=IMPORTER_VERSION)
    return data, provenance
