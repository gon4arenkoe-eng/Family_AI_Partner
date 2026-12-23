from app.domains.governance.audit import canonical_payload


def test_secrets_are_redacted_before_audit_hashing():
    payload = {"token": "abc", "nested": {"password": "pw", "ok": "visible"}}
    serialized = canonical_payload(payload)
    assert "abc" not in serialized
    assert "pw" not in serialized
    assert "visible" in serialized
    assert "[REDACTED]" in serialized
