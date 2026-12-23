from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_phase3_required_modules_exist():
    required = [
        "app/domains/memory/storage.py",
        "app/domains/memory/retrieval.py",
        "app/domains/memory/ranking.py",
        "app/domains/memory/embeddings.py",
        "app/domains/memory/provenance.py",
        "app/domains/memory/lineage.py",
        "app/domains/memory/temporal.py",
        "app/domains/memory/contradiction.py",
        "app/domains/memory/consolidation.py",
        "app/domains/memory/retention.py",
        "app/domains/memory/privacy_filter.py",
        "app/domains/memory/governance_hook.py",
        "app/domains/memory/api.py",
        "app/migrations/versions/0003_phase3_memory.py",
        "verify_phase3.ps1",
    ]
    for rel in required:
        assert (ROOT / rel).exists(), rel


def test_memory_responsibilities_remain_separate():
    storage = (ROOT / "app/domains/memory/storage.py").read_text(encoding="utf-8")
    retrieval = (ROOT / "app/domains/memory/retrieval.py").read_text(encoding="utf-8")
    governance = (ROOT / "app/domains/memory/governance_hook.py").read_text(encoding="utf-8")
    assert "class MemoryStore" in storage
    assert "class MemoryRetriever" in retrieval
    assert "authorize_memory_write" in governance
