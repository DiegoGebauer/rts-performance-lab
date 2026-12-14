from typing import Literal, TypeVar

from .capabilities import capabilities
from .engine_schemas import (
    ENGINE_OUTPUTS, Engine, Limitation, MapResponse, ProductionResponse, Reason, ResultStatus, TacticalResponse,
)
from .errors import ApiError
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
    limitations: list[Limitation] = []
    status: ResultStatus | Literal["not_computed", "gated"] = "not_computed"
    reason: Reason | None = "engines_disabled" if stored is None and not config.engines else "reupload_required"
    data = {}
    if stored is not None and stored.identity == identity:
        build, save, catalog_id = stored.build, stored.save_version, stored.catalog_id
        status, reason = stored.status, stored.reason
        if status == "unsupported" and reason != "incomplete_match" and catalog_id is None:
            limitations = ["catalog_unavailable"]
    else:
        stored = None

    gates = capabilities(engine, build, save, stored.start if stored is not None else None,
                         catalog=catalog_id is not None, experimental=config.experimental)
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

    return response.model_validate(dict(engine=engine, engine_version=identity.engine_version,
                                        configuration=identity.configuration, build=build, save_version=save,
                                        catalog_id=catalog_id, status=status, reason=reason, capabilities=gates,
                                        limitations=limitations, data=data))
