import re
from pathlib import Path


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"PHASE2R_CI_GATE=FAIL: {message}")


def main() -> None:
    identity = Path("app/domains/identity/service.py").read_text(encoding="utf-8")
    ui = Path("app/ui/app.js").read_text(encoding="utf-8")
    action = Path("app/domains/action/api.py").read_text(encoding="utf-8")
    agent = Path("apps/device_agent/main.py").read_text(encoding="utf-8")
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    migration = Path(
        "app/migrations/versions/0017_phase2r_security_repair.py"
    ).read_text(encoding="utf-8")

    require("allow_legacy_actor_header" in identity, "legacy actor gate missing")
    require("Legacy actor header is disabled" in identity, "legacy actor is not fail-closed")
    require("familyActorId" not in ui, "UI stores actor UUID")
    require("X-Actor-ID" not in ui, "UI sends actor UUID")
    require("confirmed: bool" not in action, "client confirmation boolean remains")
    require("confirmation_token" in action, "single-use confirmation token missing")
    require('b.get("approved")' not in agent, "Device Agent trusts caller approval boolean")
    require("verify_signed_request" in agent, "Device Agent request signature missing")
    require('GF_AUTH_ANONYMOUS_ENABLED: "false"' in compose, "Grafana anonymous access enabled")
    require(
        'down_revision = "0016_phase14_budget"' in migration,
        "Phase 2R migration does not extend current head",
    )
    require(
        re.search(r'127\.0\.0\.1:\d+:5432', compose) is not None,
        "PostgreSQL container port 5432 is not loopback-bound",
    )
    for port in ("6379", "8000", "9090", "3000"):
        require(
            f"127.0.0.1:{port}:{port}" in compose,
            f"port {port} is not loopback-bound",
        )
    print("PHASE2R_CI_GATE=PASS")


if __name__ == "__main__":
    main()
