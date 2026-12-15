"""Estado de juego experimental con huecos de cancelación por entrada individual."""

from . import game_state_v2 as v2, game_state_v3 as v3
from .game_state import Row

VERSION = 4


def build(replay, catalog, initial, sync=None, *, commands=None, civs=None, duplicate_rule=False,
          id_order_bound=True, modifiers=True, dynamic_builders=False, calibration=None) -> Row:
    state = v2._build(replay, catalog, initial, sync, commands=commands, civs=civs, duplicate_rule=duplicate_rule,
                      id_order_bound=id_order_bound, modifiers=modifiers, dynamic_builders=dynamic_builders,
                      calibration=calibration, bounds_rule=v3._bounds, reliability_horizon=v3._horizon,
                      cancel_slots="unit")
    state["algorithm"]["version"] = VERSION
    return state


def state_at(state, t_ms) -> Row:
    return v3.state_at(state, t_ms)
