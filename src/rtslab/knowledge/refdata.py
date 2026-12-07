"""Nombres de civs/unidades/tecnologías (aocref vía mgz, dataset DE 33315: puede no cubrir el parche actual)
y duración nominal de producción del TC. Desconocido -> 'unit_<id>' / 'tech_<id>'.
"""
from functools import lru_cache
from mgz.reference import get_dataset, get_consts
from mgz.util import Version


@lru_cache(None)
def _ds():
    return get_dataset(Version.DE, [])


def dataset_id():
    i, d = _ds(); return f"{i}:{d['dataset']['version']}"


def civ(i):
    if i is None:
        return None
    c = _ds()[1]["civilizations"].get(str(i)); return c["name"] if c else f"civ_{i}"


def obj(i): return _ds()[1]["objects"].get(str(i)) or f"unit_{i}"
def map_names(): return _ds()[1]["maps"]
def tech(i): return _ds()[1]["technologies"].get(str(i)) or f"tech_{i}"
def leaderboard(i): return get_consts()["leaderboards"].get(str(i), f"leaderboard_{i}")


@lru_cache(None)
def villager_ids():
    return {int(k) for k, v in _ds()[1]["objects"].items() if v == "Villager"}


def tech_id(name):
    return next(int(k) for k, v in _ds()[1]["technologies"].items() if v == name)


AGE_TECHS = {"Feudal Age": 1, "Castle Age": 2, "Imperial Age": 3}  # nombre -> índice de edad
# Duraciones nominales (s, velocidad 1.0) de lo que ocupa la cola del TC. Supuesto documentado.
TC_SECONDS = {"Villager": 25, "Loom": 25, "Feudal Age": 130, "Castle Age": 160, "Imperial Age": 190,
              "Wheelbarrow": 75, "Hand Cart": 55, "Town Watch": 25, "Town Patrol": 40}
# Unidades que NO se cuentan como militares en "producción militar" (lista mínima, revisable).
NON_MILITARY = {"Villager", "Fishing Ship", "Trade Cart", "Trade Cog", "Transport Ship", "Monk", "Missionary"}
