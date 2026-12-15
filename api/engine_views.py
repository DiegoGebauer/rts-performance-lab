from typing import Any, Literal, TypeVar

from rtslab.knowledge.catalog import load as load_catalog
from rtslab.knowledge.refdata import NON_MILITARY
from rtslab.knowledge.names import resolve

from .capabilities import capabilities
from .catalogs import checks_catalog, engine_catalog, name_build
from .engine_schemas import (
    ENGINE_OUTPUTS, Engine, EngineOutput, Limitation, MapData, MapResponse, OrderRemoval, ProductionResponse,
    Reason, ResultStatus, StoredProductionData, TacticalResponse,
)
from .errors import ApiError
from .map_buildings import map_buildings
from .repo import EngineRecord, Repository, engine_build
from .schemas import StoredAnalysis
from .settings import Settings
from .transport import MAX_ENGINE_PAYLOAD, unpack_zlib
from .version import engine_identities, signature

Response = TypeVar("Response", MapResponse, TacticalResponse, ProductionResponse)


def _engine_output(engine: Engine, stored: EngineRecord) -> EngineOutput:
    try:
        if stored.payload is None or not 0 < stored.payload_bytes <= MAX_ENGINE_PAYLOAD:
            raise ValueError
        raw = unpack_zlib(stored.payload, stored.payload_bytes)
        if len(raw) != stored.payload_bytes:
            raise ValueError
        return ENGINE_OUTPUTS[engine].model_validate_json(raw)
    except Exception:
        raise ApiError("analysis_failed") from None


def coach_removals(repo: Repository, match_id: str, analysis: StoredAnalysis, config: Settings
                   ) -> list[OrderRemoval] | None:
    build, save = engine_build(analysis)
    # Evita leer el resultado privado del motor cuando el build carece de las comprobaciones.
    gates = capabilities("production", build, save, None, catalog=True, experimental=False)
    if not any(g.id == "production.ordered" and g.state == "enabled" for g in gates):
        return None
    _, stored = repo.get_engine_result(match_id, signature(), "production")
    if (stored is None or stored.status != "ok" or stored.identity != engine_identities()["production"]
            or stored.catalog_id is None or (stored.build, stored.save_version) != (build, save)):
        return None
    catalog = engine_catalog("production", build, config.catalog_dir)
    if catalog is None or catalog.id != stored.catalog_id:
        return None
    try:
        data = _engine_output("production", stored).data
    except ApiError:
        return None
    return data.order_removals if isinstance(data, StoredProductionData) else None


def engine_view(repo: Repository, match_id: str, engine: Engine, config: Settings,
                response: type[Response]) -> Response:
    identity = engine_identities()[engine]
    analysis, stored = repo.get_engine_result(match_id, signature(), engine)
    build, save = engine_build(analysis)
    catalog_id = None
    start = None
    limitations: list[Limitation] = []
    status: ResultStatus | Literal["not_computed", "gated"] = "not_computed"
    reason: Reason | None = "engines_disabled" if stored is None and not config.engines else "reupload_required"
    data = {}
    catalog = None
    if stored is not None and stored.identity == identity:
        build, save, catalog_id = stored.build, stored.save_version, stored.catalog_id
        start = stored.start
        status, reason = stored.status, stored.reason
        if checks_catalog(engine, status, reason, catalog_id):
            catalog = engine_catalog(engine, build, config.catalog_dir)
            current_id = catalog.id if catalog is not None else None
            if catalog_id != current_id:
                status, reason, catalog_id, stored = "not_computed", "catalog_changed", current_id, None
        if status == "unsupported" and reason != "incomplete_match" and catalog_id is None:
            limitations = ["catalog_unavailable"]
    else:
        stored = None

    gates = capabilities(engine, build, save, start,
                         catalog=stored is not None and catalog_id is not None, experimental=config.experimental)
    if stored is not None and stored.status == "ok":
        result = _engine_output(engine, stored)
        if result.data is None:
            raise ApiError("analysis_failed")
        limitations = result.limitations
        visible = {gate.id.split(".")[1] for gate in gates if gate.state != "gated"}
        if engine == "production":
            if "ordered" in visible:
                visible.add("unit_orders")
            if "estimates" in visible:
                visible.add("unit_estimates")
        data = result.data.model_dump(include=visible)
        if engine == "tactical":
            if "building_links" not in visible:
                for destination in data.get("destinations") or []:
                    destination["near_building"] = None
                    destination["targets_initial_town_center"] = None
            if not data.get("windows"):
                limitations = [limit for limit in limitations if limit != "windows_are_hypotheses"]
        if all(value is None for value in data.values()):
            status = "gated"

    if engine == "production" and (data.get("unit_orders") is not None or data.get("unit_estimates") is not None):
        names_build = name_build(analysis)
        if names_build is None:
            catalog = None
        elif catalog is None or catalog.data["build"] != names_build:
            catalog, _ = load_catalog(names_build, config.catalog_dir)
        if data.get("unit_orders") is not None:
            summary = data["unit_orders"]
            for participant in summary["participants"]:
                for unit in participant["units"]:
                    name = resolve(catalog, "unit", unit["unit_id"]).name
                    unit["name"] = name
                    if unit["group"] == "military":
                        unit["group"] = "non_military" if name in NON_MILITARY else "military" if name else None
            for row in summary["cancellations"] or []:
                row["name"] = resolve(catalog, "unit", row["unit_id"]).name
        for row in data.get("unit_estimates") or []:
            row["name"] = resolve(catalog, "unit", row["unit_id"]).name

    payload: dict[str, Any] = dict(engine=engine, engine_version=identity.engine_version,
                                  configuration=identity.configuration, build=build, save_version=save,
                                  catalog_id=catalog_id, status=status, reason=reason, capabilities=gates,
                                  limitations=limitations, data=data)
    if engine == "spatial":
        map_data = MapData.model_validate(data)
        names_build = name_build(analysis)
        if (map_data.constructions or map_data.fortifications) and names_build is not None:
            if catalog is None or catalog.data["build"] != names_build:
                catalog, _ = load_catalog(names_build, config.catalog_dir)
        else:
            catalog = None
        payload["buildings"] = map_buildings(map_data, catalog)
    return response.model_validate(payload)
