import os

import httpx
import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_LIVE_PHASE2_TESTS") != "1", reason="live phase2 gate only")
BASE="http://localhost:8000/api/v1"
OWNER="11111111-1111-1111-1111-111111111111"
ADULT="22222222-2222-2222-2222-222222222222"
CHILD="44444444-4444-4444-4444-444444444444"


def h(actor): return {"X-Actor-ID": actor}


def test_who_identity_is_mandatory_and_unambiguous():
    with httpx.Client(timeout=10) as c:
        assert c.get(f"{BASE}/identity/members").status_code == 401
        r=c.get(f"{BASE}/identity/members",headers=h(OWNER)); assert r.status_code==200
        assert len(r.json())==5


def test_private_adult_data_denied_to_owner_without_consent_then_revocation_is_immediate():
    with httpx.Client(timeout=10) as c:
        before=c.get(f"{BASE}/privacy/domains/{ADULT}",headers=h(OWNER)); assert before.status_code==200
        assert all(x["domain_key"]!="private_notes" for x in before.json())
        grant=c.post(f"{BASE}/consent",headers=h(ADULT),json={"granted_to":OWNER,"scope":"read:private_notes","revocable":True})
        assert grant.status_code==200
        visible=c.get(f"{BASE}/privacy/domains/{ADULT}",headers=h(OWNER)); assert visible.status_code==200
        assert any(x["domain_key"]=="private_notes" for x in visible.json())
        revoke=c.delete(f"{BASE}/consent/{grant.json()['id']}",headers=h(ADULT)); assert revoke.status_code==200
        after=c.get(f"{BASE}/privacy/domains/{ADULT}",headers=h(OWNER)); assert after.status_code==200
        assert all(x["domain_key"]!="private_notes" for x in after.json())


def test_governance_risk_and_confirmation_and_emergency_stop():
    with httpx.Client(timeout=10) as c:
        req={"action_ref":"gate2-financial","action_type":"financial","capability":"financial","scope":"allowance","risk_category":"financial","reversible":True}
        r=c.post(f"{BASE}/governance/evaluate",headers=h(CHILD),json=req); assert r.status_code==200
        assert r.json()["risk_level"] in {"high","critical"}; assert r.json()["decision"]=="require_confirmation"
        stop=c.post(f"{BASE}/emergency-stop",headers=h(OWNER)); assert stop.status_code==200 and stop.json()["active"]
        deny=c.post(f"{BASE}/governance/evaluate",headers=h(OWNER),json={"action_ref":"gate2-stop","action_type":"read","capability":"governance.evaluate","scope":"anything","reversible":True}); assert deny.status_code==200
        assert deny.json()["decision"]=="deny"; assert "core-immutable:emergency-stop" in deny.json()["policy_refs"]
        rel=c.delete(f"{BASE}/emergency-stop",headers=h(OWNER)); assert rel.status_code==200 and not rel.json()["active"]
