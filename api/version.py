import ast
from functools import lru_cache
from importlib.metadata import version

from .schemas import API_VERSION, CONTRACT_VERSION, Version
from .settings import ROOT


@lru_cache
def versions() -> Version:
    # Las constantes viven en un módulo que también importa el almacenamiento local.
    source = ROOT / "src" / "rtslab" / "service.py"
    names = {"APP_VERSION", "RESULT_SCHEMA"}
    constants = {}
    for node in ast.parse(source.read_text(encoding="utf8")).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id in names:
                constants[target.id] = ast.literal_eval(node.value)
    return Version(api=API_VERSION, contract=CONTRACT_VERSION, engine=constants["APP_VERSION"],
                   result_schema=constants["RESULT_SCHEMA"], parser="mgz==" + version("mgz"))


def signature() -> str:
    info = versions()
    return f"{info.result_schema}/{info.parser}/c1/{info.contract}"
