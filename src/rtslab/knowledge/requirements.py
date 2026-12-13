"""Prerrequisitos del esquema 4. El 3 se deja intacto para no cambiar resultados vigentes.

En los nodos `BuildingTech`/`BuildingNonTech`, `link_id` apunta al nodo previo del árbol, que puede ser una tecnología,
una unidad o un edificio. El 3 lo trata siempre como edificio.
"""

from collections import defaultdict

RELATIONS = ("BuildingTech", "BuildingNonTech")
KINDS = {"Unit": "unit", "Building": "building", "Tech": "tech"}


def _nodes(row):
    """Nodos originales de una regla; las mejoras sintetizadas guardan el suyo en `source.tech`."""
    source = row.get("source")
    if isinstance(source, dict) and "unit_upgrade" in source:
        source = source.get("tech")
    rows = source if isinstance(source, list) else [source]
    return [node for node in rows if isinstance(node, dict) and "link_node_type" in node]


def _positive(value):
    return int(value) if str(value).isdigit() and int(value) > 0 else None


def _resolve(node, index):
    """(clase, id) del requisito de un nodo, o None si la fuente no permite decidirlo."""
    building, link = _positive(node.get("building_id")), _positive(node.get("link_id"))
    if link is None or link == building:
        return ("building", building) if building else None
    candidates = index.get(link, [])
    kinds = {kind for kind, at in candidates if at == building} or {kind for kind, _ in candidates}
    if len(kinds) == 1:
        return kinds.pop(), link
    if node.get("use_type") == "Building" and "building" in kinds:
        return "building", link
    return None


def repair(rules):
    for tree in rules.values():
        index = defaultdict(list)
        for rows in tree.values():
            for row in rows.values():
                for node in _nodes(row):
                    index[node["node_id"]].append((KINDS[node["use_type"]], _positive(node.get("building_id"))))
        for rows in tree.values():
            for row in rows.values():
                nodes = [n for n in _nodes(row) if n["link_node_type"] in RELATIONS]
                if not nodes or len(nodes) != len(_nodes(row)):
                    continue
                found = [_resolve(node, index) for node in nodes]
                options = {option for option in found if option is not None}
                relation = nodes[0]["link_node_type"]
                requirement = None
                if None in found:
                    pass
                elif len(options) == 1:
                    kind, ident = next(iter(options))
                    requirement = dict(kind=kind, id=ident, relation=relation)
                elif {kind for kind, _ in options} == {"building"}:
                    # Se puede entrenar en varios edificios: basta con uno.
                    requirement = dict(kind="building", id=None, any_of=sorted(i for _, i in options),
                                       relation=relation)
                row["requires"] = requirement
