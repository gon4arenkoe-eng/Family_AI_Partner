import json
from pathlib import Path


def test_openapi_31_and_canonical_namespace():
    spec = json.loads(Path("docs/api/openapi.json").read_text(encoding="utf-8"))
    assert spec["openapi"].startswith("3.1")
    assert spec["servers"][0]["url"] == "/api/v1"
