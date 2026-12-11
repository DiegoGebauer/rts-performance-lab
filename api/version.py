import ast
from functools import lru_cache
from importlib.metadata import version

from rtslab.analysis.investment import ALGORITHM_VERSION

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
