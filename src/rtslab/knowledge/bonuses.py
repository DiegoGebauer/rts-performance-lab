"""Gramática cerrada para descripciones, sin reglas ejecutables."""

from collections import defaultdict
from html import unescape
import re

AGES = ("Dark", "Feudal", "Castle", "Imperial")
AGE = "(?:" + "|".join(AGES) + ")"
RESOURCE = r"(?P<resource>food|wood|gold|stone)"
VALUES = r"(?P<values>[0-9]+(?:/[0-9]+)*)"
SINGLE = r"(?P<values>[0-9]+)"
TARGET = r"(?P<target>.+?)"
PATTERNS = {
    "cost_percent": rf"{TARGET} costs? -{VALUES}%(?: {RESOURCE})?",
    "cost_flat": rf"{TARGET} costs? -{SINGLE} {RESOURCE}",
    "free": rf"{TARGET} free",
    "work_rate_percent": rf"{TARGET} works? \+{VALUES}% faster",
    "range_add": rf"{TARGET} \+{VALUES} range",
    "hp_percent": rf"{TARGET} \+{VALUES}% HP",
    "line_of_sight_add": rf"{TARGET} \+{SINGLE} line of sight",
}
AGE_UP = re.compile(rf"Advancing to (?P<target>the next|{AGE}) Age costs -{SINGLE}%(?: {RESOURCE})?", re.I)
AGE_SUFFIX = re.compile(rf" (?P<mode>starting in|in) (?P<ages>{AGE}(?:/{AGE}){{0,3}}) Age$", re.I)
BREAK = re.compile(r"<br\s*/?>[ \t]*\r?\n?|\r?\n", re.I)
SECTION = re.compile(r"(?:<b>)?(Unique Units?|Unique Techs?|Team Bonus):\s*(?:</b>)?\s*(.*)", re.I)
FORBIDDEN = re.compile(r"[;:()<>]|\b(?:but|per|maximum|also|except|while|whereas|unless|until)\b", re.I)
TARGET_EFFECT = re.compile(
    r"[%+]|-\d|\b(?:costs?|works?|faster|free|receives?|gains?|have|has|generates?|gathers?|"
    r"moves?|fires?|trains?|repairs?|creates?|produces?|can|are|is|and then|or|advancing|available|earlier)\b|"
                           r"\band$", re.I)
GROUP = re.compile(r"^(?:infantry|buildings|units|technologies|upgrades)$|(?:-line| (?:units|technologies|upgrades))$", re.I)
SEPARATOR = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.I)
TARGET_NAME = re.compile(r"\w[\w ’'&.-]*")


def lines(text):
    """Extrae las viñetas de civ y las frases de equipo, uniendo continuaciones."""
    scope = "civ"
    current = ""
    for segment in BREAK.split(text):
        line = unescape(segment).strip()
        section = SECTION.fullmatch(line)
        bullet = line.startswith("•")
        if (not line or section or bullet) and current:
            yield scope, current
            current = ""
        if section:
            scope = "team" if section[1].lower() == "team bonus" else "unique"
            line = section[2].strip()
            bullet = line.startswith("•")
        if not line or scope == "unique":
            continue
        if bullet:
            current = line[1:].strip()
        elif current:
            current += ("" if current.endswith("/") or line.startswith("/") else " ") + line
        elif scope == "team":
            current = line
    if current:
        yield scope, current


def _name_index(entities):
    names = defaultdict(set)
    for kind, rows in entities.items():
        for ident, row in rows.items():
            if row.get("name"):
                names[row["name"]].add((kind, int(ident)))
    return names


def _targets(text, names, kinds):
    targets = []
    for name in SEPARATOR.split(text):
        if GROUP.search(name):
            return []
        matches = set(names.get(name, ()))
        if not matches and name.endswith("s"):
            matches = names.get(name[:-1], set())
        matches = {match for match in matches if match[0] in kinds}
        # Las variantes de un edificio comparten nombre; dos unidades homónimas, en cambio, son ambiguas.
        if len(matches) != 1 and {kind for kind, _ in matches} != {"building"}:
            return []
        targets.extend(dict(kind=kind, id=ident) for kind, ident in sorted(matches))
    return targets


def parse(civ, scope, text, names):
    if FORBIDDEN.search(text):
        return None
    ages, age_mode = [], None
    phrase = text
    if age := AGE_SUFFIX.search(phrase):
        ages = [f"{part.title()} Age" for part in age["ages"].split("/")]
        age_mode = "starting" if age["mode"].lower() == "starting in" else "in"
        if len(set(ages)) != len(ages) or (age_mode == "starting" and len(ages) != 1):
            return None
        phrase = phrase[:age.start()]
    match = AGE_UP.fullmatch(phrase)
    if match:
        if ages:
            return None
        kind = "age_up_cost_percent"
        target = match["target"] + " Age"
    else:
        for kind, pattern in PATTERNS.items():
            match = re.fullmatch(pattern, phrase, re.I)
            if match:
                break
        else:
            return None
        target = match["target"]
        if (TARGET_EFFECT.search(target) or any(not TARGET_NAME.fullmatch(part) for part in SEPARATOR.split(target))
                or re.search(r"\b(?:in|starting in)\s+" + AGE + r"\b", target, re.I)
                or (ages and kind == "free")):
            return None
    parts = match.groupdict()
    values = [int(part) for part in parts["values"].split("/")] if "values" in parts else []
    if values and len(values) != (len(ages) or 1):
        return None
    if kind in ("cost_percent", "cost_flat", "age_up_cost_percent"):
        values = [-value for value in values]
    # Una tecnología puede llamarse como un grupo ("Warships"): solo es objetivo si la frase habla de investigarla.
    targets = _targets(target, names, ("unit", "building", "tech") if kind in ("free", "age_up_cost_percent")
                       else ("unit", "building"))
    # Con unidades solo consta la nombrada en el texto: la fuente no permite enumerar todas sus mejoras.
    resolution = ("unresolved" if not targets else
                  "named_unit_only" if any(t["kind"] == "unit" for t in targets) else "exact")
    resource = parts.get("resource")
    return dict(civ=civ, scope=scope, kind=kind, resource=resource.lower() if resource else None,
                values=values, ages=ages, age_mode=age_mode, target_text=target, targets=targets,
                target_resolution=resolution, source_text=text,
                status="parsed_from_description", executable=False)


def extract(civ_texts, entities):
    names = _name_index(entities)
    result, descriptions, by_civ, by_kind = {}, {}, {}, {}
    totals = dict(total=0, parsed=0, resolved=0)
    for civ, text in sorted(civ_texts.items()):
        result[civ], descriptions[civ] = [], []
        counts = by_civ[civ] = dict(total=0, parsed=0, resolved=0)
        for scope, source_text in lines(text or ""):
            row = parse(civ, scope, source_text, names)
            descriptions[civ].append(dict(scope=scope, source_text=source_text, parsed=row is not None))
            totals["total"] += 1
            counts["total"] += 1
            if row is None:
                continue
            result[civ].append(row)
            kind_counts = by_kind.setdefault(row["kind"], dict(total=0, parsed=0, resolved=0))
            kind_counts["total"] += 1
            for group in (totals, counts, kind_counts):
                group["parsed"] += 1
                group["resolved"] += int(row["target_resolution"] != "unresolved")
    return result, descriptions, dict(totals, by_civ=by_civ, by_kind=by_kind)
