from pathlib import Path

from rtslab.knowledge import catalog as knowledge

from .engine_schemas import Engine
from .schemas import StoredAnalysis


def uses_catalog(engine: Engine) -> bool:
    return engine in ("spatial", "production")


def name_build(analysis: StoredAnalysis) -> int | None:
    build = analysis.header.game_build.value
    if type(build) is int and analysis.header.header_validated and analysis.completeness.state == "complete":
        return build
    return None


def engine_catalog(engine: Engine, build: int | None, catalog_dir: Path | None) -> knowledge.Catalog | None:
    if not uses_catalog(engine) or type(build) is not int or catalog_dir is None:
        return None
    active = catalog_dir / "knowledge" / str(build) / "active.json"
    if not active.exists() and not active.is_symlink():
        return None
    catalog, _ = knowledge.load(build, catalog_dir)
    if catalog is not None and catalog.schema == knowledge.EXTENDED_SCHEMA and catalog.data["build"] == build:
        return catalog
    return None


def checks_catalog(engine: Engine, status: str, reason: str | None, catalog_id: str | None) -> bool:
    if not uses_catalog(engine):
        return catalog_id is not None
    return status != "failed" and reason != "incomplete_match"
