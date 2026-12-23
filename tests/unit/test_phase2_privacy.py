from app.domains.privacy.classification import PrivacyStage, classify_pipeline
from app.domains.privacy.firewall import ContextItem, filter_context


def test_classification_is_default_deny_and_sequential():
    result = classify_pipeline({PrivacyStage.OBSERVABLE, PrivacyStage.STORABLE})
    assert [x.allowed for x in result] == [True, True, False, False, False]


def test_context_firewall_blocks_cross_owner_sensitive_inference_without_consent():
    items = [
        ContextItem("a", "member-a", "private", "x", "health"),
        ContextItem("b", "member-b", "private", "y", "health"),
    ]
    result = filter_context(items, {("member-a","private"),("member-b","private")})
    assert result == []
