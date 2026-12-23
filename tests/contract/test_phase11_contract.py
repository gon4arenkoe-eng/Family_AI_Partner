from pathlib import Path

from app.domains.autonomy.action_hook import ACTION_PIPELINE_STAGE
from app.domains.autonomy.controller import AutonomyController


def test_required_phase11_files_exist() -> None:
    required = [
        "app/domains/autonomy/levels.py",
        "app/domains/autonomy/autonomy_matrix.py",
        "app/domains/autonomy/autonomy_score.py",
        "app/domains/autonomy/controller.py",
        "app/domains/autonomy/escalation.py",
        "app/domains/autonomy/child_autonomy.py",
        "app/domains/autonomy/blast_radius.py",
        "app/domains/autonomy/budget.py",
        "app/domains/autonomy/decision.py",
        "app/domains/autonomy/action_hook.py",
        "app/domains/autonomy/api.py",
    ]
    assert not [p for p in required if not Path(p).is_file()]


def test_autonomy_boundary_is_pre_authorize() -> None:
    assert ACTION_PIPELINE_STAGE == "BEFORE_AUTHORIZE"
    assert AutonomyController.STAGE == "BEFORE_AUTHORIZE"


def test_api_contract() -> None:
    text = Path("app/domains/autonomy/api.py").read_text(encoding="utf-8")
    assert 'prefix="/api/v1/autonomy"' in text
    assert '@router.get("/matrix")' in text
    assert '@router.post("/check")' in text
    assert '@router.get("/incidents")' in text
