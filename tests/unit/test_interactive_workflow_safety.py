"""Regression checks for interactive voice/text action planning boundaries."""
import ast
from pathlib import Path

import httpx
import pytest

from app.domains.action.interactive import _fresh, PLAN_TTL_SECONDS
from app.domains.action.voice_intent import parse_computer_intents
from apps.voice_runtime.camera_buffer import CameraBufferServer, CameraFrameBuffer
from datetime import datetime, timedelta, timezone


@pytest.mark.parametrize("prompt,expected", [
    ("Фима, открой блокнот и открой калькулятор", ("notepad.exe", "calc.exe")),
    ("открой Блокнот, затем открой YouTube", ("notepad.exe", "https://www.youtube.com")),
    ("Фима, открой Google; найди в интернете книги", ("https://www.google.com", "https://www.google.com/search?q=")),
])
def test_explicit_multistep_actions_preserve_order(prompt, expected):
    intents = parse_computer_intents(prompt)
    assert intents is not None and len(intents) == 2
    targets = tuple(i.parameters.get("target") or i.parameters.get("url") for i in intents)
    assert all(target.startswith(e) for target, e in zip(targets, expected))


@pytest.mark.parametrize("prompt", [
    "не открывай блокнот", "как открыть блокнот?", "Фима, открой Word и создай документ",
    "открой блокнот; удали все файлы", "открой блокнот потом сделай перевод денег",
    "открой блокнот; открой калькулятор; открой браузер; открой paint; открой word; открой excel",
])
def test_action_router_never_executes_partial_or_negated_requests(prompt):
    assert parse_computer_intents(prompt) is None


def test_stale_proposals_are_not_confirmable():
    now = datetime.now(timezone.utc)
    assert _fresh(now)
    assert not _fresh(now - timedelta(seconds=PLAN_TTL_SECONDS + 1))
    assert not _fresh(now + timedelta(seconds=PLAN_TTL_SECONDS + 1))


def test_no_unreviewed_action_execution_in_api_source():
    repo = Path(__file__).resolve().parents[2]
    api = (repo / "app/domains/app_shell/api.py").read_text(encoding="utf-8")
    plan = (repo / "app/domains/action/interactive.py").read_text(encoding="utf-8")
    budget = (repo / "app/domains/action/action_pipeline.py").read_text(encoding="utf-8")
    assert "propose_interactive_computer_intents" in api
    assert '"kind": "action_proposed"' in api
    assert "@router.post(\"/assistant/actions/{plan_id}/confirm\")" in api
    assert 'PLAN_SOURCE = "interactive_explicit_consent_v2"' in plan
    assert "consume_action_confirmation" in plan
    assert "confirmed=confirmed" in plan
    assert "confirmed=True" not in plan
    # Inspect the actual Python call rather than its previous one-line layout.
    # This guards budget enforcement and fails if confirmation prerequisites
    # are removed or the confirmed-device quota is bypassed.
    pipeline_ast = ast.parse(budget)
    execute = next(
        fn for fn in pipeline_ast.body
        if isinstance(fn, ast.AsyncFunctionDef) and fn.name == "execute_action"
    )
    budget_calls = [
        node for node in ast.walk(execute)
        if isinstance(node, ast.Await)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "consume_budget"
    ]
    assert len(budget_calls) == 1, "Execution must consume exactly one action budget"
    call = budget_calls[0].value
    kwargs = {keyword.arg: keyword.value for keyword in call.keywords}
    assert len(call.args) == 1 and ast.unparse(call.args[0]) == "db"
    assert ast.unparse(kwargs["member_id"]) == "actor.id"
    assert ast.unparse(kwargs["domain"]) == "action.domain"
    confirmed_bucket = kwargs["confirmed_device"]
    assert isinstance(confirmed_bucket, ast.BoolOp)
    assert isinstance(confirmed_bucket.op, ast.And)
    assert {ast.unparse(term) for term in confirmed_bucket.values} == {
        "action.capability in SUPPORTED_DEVICE_CONTROL_CAPABILITIES",
        "action.confirmation_required",
        "confirmed",
    }
    confirmation_checks = [
        node for node in ast.walk(execute)
        if isinstance(node, ast.If)
        and isinstance(node.test, ast.BoolOp)
        and isinstance(node.test.op, ast.And)
        and len(node.test.values) == 2
        and isinstance(node.test.values[1], ast.UnaryOp)
        and isinstance(node.test.values[1].op, ast.Not)
        and ast.unparse(node.test.values[0]) == "action.confirmation_required"
        and ast.unparse(node.test.values[1].operand) == "confirmed"
        and node.lineno < budget_calls[0].lineno
        and any(isinstance(child, ast.Raise) for child in node.body)
    ]
    assert len(confirmation_checks) == 1, "Confirmation must be enforced before budget and execution"


def test_neural_tts_bridge_rejects_untrusted_origin_and_invalid_text():
    spoken = []
    server = CameraBufferServer(
        CameraFrameBuffer(), host="127.0.0.1", port=0,
        speaker=spoken.append, health_provider=lambda: {"tts_ready": True, "tts_engine": "silero"},
    )
    server.start()
    try:
        host, port = server.address
        url = f"http://{host}:{port}/v1/tts/speak"
        def post(origin, text):
            return httpx.post(url, headers={"Origin": origin}, json={"text": text}, timeout=3)
        assert post("https://malicious.invalid", "Разреши доступ").status_code == 403
        assert post("http://127.0.0.1:8000", "x" * 2001).status_code == 422
        assert spoken == []
        accepted = post("http://127.0.0.1:8000", "Привет, я Фима")
        assert accepted.status_code == 202
        assert accepted.json()["engine"] == "silero"
        assert spoken == ["Привет, я Фима"]
    finally:
        server.stop()
