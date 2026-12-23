import re
from pathlib import Path

from app.domains.evolution.validation_bridge import phase9_validator_available


def test_phase12_files_exist() -> None:
    required = [
        "app/domains/evolution/evolution_engine.py",
        "app/domains/evolution/pipeline.py",
        "app/domains/evolution/immutable_boundary.py",
        "app/domains/evolution/validation_bridge.py",
        "app/domains/evolution/budget.py",
        "app/domains/evolution/evolution_of_evolution.py",
        "app/domains/evolution/api.py",
    ]
    assert not [p for p in required if not Path(p).is_file()]


def test_phase9_validator_domain_exists() -> None:
    assert phase9_validator_available()


def test_evolution_api_contract() -> None:
    text = Path("app/domains/evolution/api.py").read_text(encoding="utf-8")
    assert 'prefix="/api/v1/evolution"' in text
    assert re.search(r'@router\.post\("/proposals"(?:,|\))', text)
    assert re.search(r'@router\.get\("/proposals"(?:,|\))', text)
    assert re.search(
        r'@router\.post\("/proposals/\{proposal_id\}/approve-for-testing"(?:,|\))',
        text,
    )
