import ast
from dataclasses import dataclass
from functools import lru_cache
from importlib.metadata import version

from rtslab.analysis.investment import ALGORITHM_VERSION

from .engine_schemas import Engine
from .schemas import API_VERSION, CONTRACT_VERSION, STORED_FORMAT_VERSION, Version
from .settings import ROOT


def _constants(path: str, *names: str) -> dict:
    source = ROOT / "src" / "rtslab" / path
    constants = {}
    for node in ast.parse(source.read_text(encoding="utf8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in names:
                constants[target.id] = ast.literal_eval(node.value)
    return constants


@lru_cache
def versions() -> Version:
    # El parser y las métricas se importan en el subproceso de análisis.
    constants = _constants("service.py", "APP_VERSION", "RESULT_SCHEMA")
    idle_tc = _constants("metrics/metrics.py", "IDLE_TC_VERSION")
    return Version(api=API_VERSION, contract=CONTRACT_VERSION, engine=constants["APP_VERSION"],
                   result_schema=constants["RESULT_SCHEMA"], parser="mgz==" + version("mgz"),
                   idle_tc_version=idle_tc["IDLE_TC_VERSION"])


def signature() -> str:
    info = versions()
    return f"{info.result_schema}/{info.parser}/c1/idle-tc-{info.idle_tc_version}/inv-{ALGORITHM_VERSION}/{STORED_FORMAT_VERSION}"


@dataclass(frozen=True)
class EngineIdentity:
    engine_version: int
    configuration: str
    payload_version: int


@lru_cache
def engine_identities() -> dict[Engine, EngineIdentity]:
    spatial = _constants("analysis/spatial.py", "ALGORITHM_VERSION")
    tactical = _constants("analysis/tactical.py", "ALGORITHM_VERSION")
    production = _constants("analysis/game_state_v4.py", "VERSION")
    return {
        "spatial": EngineIdentity(spatial["ALGORITHM_VERSION"], "spatial/2+view/3", 1),
        "tactical": EngineIdentity(tactical["ALGORITHM_VERSION"], "hostile_target/1+review/1+pi2/1", 2),
        "production": EngineIdentity(production["VERSION"], "queues/3+bounds/3+unit-orders/2", 3),
    }
