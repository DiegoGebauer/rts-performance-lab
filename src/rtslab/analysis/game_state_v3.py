"""Cotas experimentales de creación por selección y orden de IDs."""

from bisect import bisect_left
from collections import defaultdict

from . import game_state_v2 as v2
from .game_state import Row, _value

VERSION = 3
FISH_TRAP = 199
NON_VILLAGER_BUILDS = {FISH_TRAP, 598, 1665}
MULE_CART = 1808


def _bounds(events, maximum, buildings, links, excluded, selected, entities, id_order_bound):
    bounds: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    if maximum is None:
        return bounds
    villagers, fishing = set(), set()
    linked_orders = {link["build_seq"] for link in links.values()}
    for event in events:
        action, seq, ids = (event[k] for k in ("action", "seq", "ids"))
        if action == "WALL":
            villagers.update(ids)
        elif action == "BUILD":
            kind = buildings[seq]["building_id"]
            if kind == FISH_TRAP:
                fishing.update(ids)
            if kind not in NON_VILLAGER_BUILDS:
                villagers.update(ids)
            if kind == MULE_CART and seq not in linked_orders:
                bounds[event["player"]]["mule_carts"].append(event["t_ms"])
    villagers.difference_update(fishing)

    # El mínimo de tiempos del sufijo de IDs acota la existencia aunque falte un enlace de edificio.
    ids_with_refs, earliest = [], []
    if id_order_bound:
        for ident, row in sorted(entities.items()):
            time = row["first_reference"].get("t_ms")
            if ident > maximum and time is not None:
                ids_with_refs.append(ident)
                earliest.append(time)
        for index in range(len(earliest) - 2, -1, -1):
            earliest[index] = min(earliest[index], earliest[index + 1])

    for ident in selected:
        if ident <= maximum or ident in excluded:
            continue
        entity = entities[ident]
        first = entity["selectors"][0]
        player, time = first["player"], first["t_ms"]
        bound = min(time, earliest[bisect_left(ids_with_refs, ident)]) if id_order_bound else time
        labels = ("units", "villagers") if ident in villagers else ("units",)
        for label in labels:
            bounds[player][label].append(bound)
            entity.setdefault("lower_bounds", {})[label] = dict(
                player=player, t_ms=bound, evidence="reconstructed", guaranteed=False)
            if bound < time:
                entity.setdefault("id_order_bounds", {}).setdefault(str(player), {})[label] = _value(
                    bound, "reconstructed", guaranteed=False, retrospective=True, first_selection_ms=time)
    return bounds


def _horizon(t_ms):
    return "0-10" if t_ms < 600_000 else "10-20" if t_ms < 1_200_000 else "20+"


def build(replay, catalog, initial, sync=None, *, commands=None, civs=None, duplicate_rule=False,
          id_order_bound=True, modifiers=True, dynamic_builders=False, calibration=None) -> Row:
    """Reutiliza las colas de v2 y reconstruye cotas retrospectivas por entidad."""
    state = v2._build(replay, catalog, initial, sync, commands=commands, civs=civs, duplicate_rule=duplicate_rule,
                      id_order_bound=id_order_bound, modifiers=modifiers, dynamic_builders=dynamic_builders,
                      calibration=calibration, bounds_rule=_bounds, reliability_horizon=_horizon)
    state["algorithm"]["version"] = VERSION
    return state


def state_at(state, t_ms) -> Row:
    view = v2.state_at(state, t_ms)
    for player in view["players"].values():
        row = player["production"]
        player["production"] = dict(row, reliability=dict(row["reliability"], horizon=_horizon(view["t_ms"])))
    return view
