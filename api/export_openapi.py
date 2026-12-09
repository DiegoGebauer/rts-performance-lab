import json
from pathlib import Path

from .main import create_app
from .settings import Settings


def render_openapi() -> bytes:
    schema = create_app(Settings()).openapi()
    return (json.dumps(schema, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf8")


if __name__ == "__main__":
    Path(__file__).with_name("openapi.json").write_bytes(render_openapi())
