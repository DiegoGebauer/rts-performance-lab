from typing import Any, Literal, TypeVar

from rtslab.knowledge.catalog import load as load_catalog

from .capabilities import capabilities
from .catalogs import checks_catalog, engine_catalog, name_build
from .engine_schemas import (
    ENGINE_OUTPUTS, Engine, Limitation, MapData, MapResponse, ProductionResponse, Reason, ResultStatus, TacticalResponse,
)
from .errors import ApiError
from .map_buildings import map_buildings
from .repo import Repository, engine_build
from .settings import Settings
from .transport import MAX_ENGINE_PAYLOAD, unpack_zlib
from .version import engine_identities, signature

Response = TypeVar("Response", MapResponse, TacticalResponse, ProductionResponse)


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
        try:
            if stored.payload is None or not 0 < stored.payload_bytes <= MAX_ENGINE_PAYLOAD:
                raise ValueError
            raw = unpack_zlib(stored.payload, stored.payload_bytes)
            if len(raw) != stored.payload_bytes:
                raise ValueError
            result = ENGINE_OUTPUTS[engine].model_validate_json(raw)
            if result.data is None:
                raise ValueError
        except Exception:
            raise ApiError("analysis_failed") from None
        limitations = result.limitations
        visible = {gate.id.split(".")[1] for gate in gates if gate.state != "gated"}
        data = result.data.model_dump(include=visible)
        if all(value is None for value in data.values()):
            status = "gated"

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
