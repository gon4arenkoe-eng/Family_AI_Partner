from __future__ import annotations

import importlib.util

from .contracts import ValidationEvidence


class IndependentValidationRequired(RuntimeError):
    pass


def phase9_validator_available() -> bool:
    return importlib.util.find_spec("app.domains.validation") is not None


def require_independent_validation(evidence: ValidationEvidence | None) -> None:
    if evidence is None:
        raise IndependentValidationRequired("Phase 9 independent validation evidence is required")
    if evidence.creator_is_validator:
        raise IndependentValidationRequired("Creator != Validator")
    if not evidence.all_passed:
        raise IndependentValidationRequired("independent validation metrics failed")
