from pathlib import Path


def test_phase8_modules_exist():
    required = [
        "app/domains/learning/feedback_loop.py",
        "app/domains/learning/error_engine.py",
        "app/domains/learning/hypothesis_engine.py",
        "app/domains/learning/experiment_engine.py",
        "app/domains/learning/rule_lifecycle.py",
        "app/domains/learning/meta_learning.py",
        "app/domains/learning/metrics.py",
        "app/domains/learning/api.py",
        "app/migrations/versions/0009_phase8_learning_error_feedback.py",
    ]
    for item in required:
        assert Path(item).exists(), item


def test_phase8_router_is_registered():
    text = Path("app/main.py").read_text(encoding="utf-8")
    assert "learning_router" in text
    env = Path("app/migrations/env.py").read_text(encoding="utf-8")
    assert "learning_models" in env
