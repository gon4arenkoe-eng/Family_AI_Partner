from pathlib import Path


def test_phase1_required_files_exist():
    required = [
        "Dockerfile",
        "docker-compose.yml",
        "alembic.ini",
        "app/main.py",
        "app/core/db/models.py",
        "app/core/eventbus/outbox.py",
        "app/workers/outbox_worker.py",
        "app/workers/event_consumer.py",
        "app/scheduler/main.py",
        "infrastructure/prometheus/prometheus.yml",
        "infrastructure/grafana/dashboards/platform.json",
        "scripts/backup_postgres.ps1",
        "scripts/restore_test.ps1",
        "verify_phase1.ps1",
    ]
    missing = [p for p in required if not Path(p).exists()]
    assert not missing, f"Missing: {missing}"
