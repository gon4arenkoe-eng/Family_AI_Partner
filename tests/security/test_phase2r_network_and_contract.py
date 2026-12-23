import re
from pathlib import Path


def test_local_services_are_bound_to_loopback():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    assert re.search(r"127\.0\.0\.1:\d+:5432", compose)
    for port in ("6379", "8000", "9090", "3000"):
        assert f"127.0.0.1:{port}:{port}" in compose
    assert 'GF_AUTH_ANONYMOUS_ENABLED: "false"' in compose


def test_phase2r_migration_extends_existing_head():
    migration = Path(
        "app/migrations/versions/0017_phase2r_security_repair.py"
    ).read_text(encoding="utf-8")
    assert 'revision = "0017_phase2r_security"' in migration
    assert 'down_revision = "0016_phase14_budget"' in migration
    for table in (
        "auth_credentials",
        "auth_sessions",
        "enrollment_tokens",
        "action_confirmations",
    ):
        assert f'"{table}"' in migration


def test_internal_api_is_fail_closed_without_configured_secret():
    source = Path("app/core/security/internal_api.py").read_text(encoding="utf-8")
    assert 'settings.app_env.lower() == "local"' not in source
    assert "hmac.compare_digest" in source


def test_device_control_still_requires_owner_and_phase6_pipeline():
    action_api = Path("app/domains/action/api.py").read_text(encoding="utf-8")
    pipeline = Path("app/domains/action/action_pipeline.py").read_text(encoding="utf-8")
    shell = Path("app/domains/app_shell/api.py").read_text(encoding="utf-8")
    assert "require_owner(actor)" in action_api
    assert "execute_device_command" in pipeline
    assert "Direct device writes are disabled" in shell
