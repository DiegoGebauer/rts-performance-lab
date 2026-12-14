from pathlib import Path

from rtslab.knowledge import catalog as knowledge

from .schemas import StoredAnalysis


def name_build(analysis: StoredAnalysis) -> int | None:
    build = analysis.header.game_build.value
    if type(build) is int and analysis.header.header_validated and analysis.completeness.state == "complete":
        return build
    return None


def engine_catalog(build: int | None, catalog_dir: Path | None) -> knowledge.Catalog | None:
    if type(build) is not int or catalog_dir is None:
        return None
    active = catalog_dir / "knowledge" / str(build) / "active.json"
    if not active.exists() and not active.is_symlink():
        return None
    catalog, _ = knowledge.load(build, catalog_dir)
    if catalog is not None and catalog.schema == knowledge.EXTENDED_SCHEMA and catalog.data["build"] == build:
        return catalog
    return None


def checks_catalog(status: str, reason: str | None) -> bool:
    return status != "failed" and reason != "incomplete_match"
