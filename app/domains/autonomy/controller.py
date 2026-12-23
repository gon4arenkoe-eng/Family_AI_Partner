from __future__ import annotations

from .autonomy_matrix import AutonomyMatrix
from .autonomy_score import AutonomyScore
from .blast_radius import BlastRadius
from .blast_radius import requires_confirmation as blast_requires_confirmation
from .child_autonomy import cap_for_role
from .decision import AutonomyDecision, AutonomyEffect
from .levels import AutonomyLevel


class AutonomyController:
    """Single pre-AUTHORIZE autonomy boundary.

    This controller does not authorize an action. It only decides the required
    human-control mode. Governance/Authorization remain authoritative.
    """

    STAGE = "BEFORE_AUTHORIZE"

    def __init__(self, matrix: AutonomyMatrix) -> None:
        self.matrix = matrix

    def check(
        self,
        *,
        domain: str,
        action_ref: str,
        score: AutonomyScore,
        risk: float,
        reversibility: float,
        confidence: float,
        blast_radius: BlastRadius,
        actor_role: str = "adult",
        emergency_active: bool = False,
        policy_allows: bool = True,
        consent_allows: bool = True,
        risk_of_inaction: float = 0.0,
    ) -> AutonomyDecision:
        level = self.matrix.level(domain)

        if not policy_allows or not consent_allows:
            return self._decision(domain, action_ref, AutonomyLevel.BLOCKED, AutonomyEffect.BLOCK, "policy_or_consent_denied", score, blast_radius)

        if emergency_active:
            # Emergency never widens authority; it only collapses autonomy.
            if domain in {"governance", "immutable_core"}:
                return self._decision(domain, action_ref, AutonomyLevel.BLOCKED, AutonomyEffect.BLOCK, "emergency_blocked_domain", score, blast_radius)
            level = min(level, AutonomyLevel.MANUAL)

        child_cap = cap_for_role(actor_role)
        if child_cap is not None:
            level = min(level, child_cap)

        if level == AutonomyLevel.BLOCKED:
            return self._decision(domain, action_ref, level, AutonomyEffect.BLOCK, "domain_blocked", score, blast_radius)

        # Large blast radius overrides accumulated trust, even on A4.
        if blast_requires_confirmation(blast_radius):
            return self._decision(domain, action_ref, level, AutonomyEffect.CONFIRM, "blast_radius_requires_confirmation", score, blast_radius, True, "strong")

        # High risk / low reversibility / low confidence also force confirmation.
        if risk >= 0.70 or reversibility <= 0.25 or confidence < 0.65:
            return self._decision(domain, action_ref, level, AutonomyEffect.CONFIRM, "risk_boundary", score, blast_radius, True, "strong")

        # Children/teens require parent confirmation for action execution.
        if child_cap is not None and level >= AutonomyLevel.SUPERVISED:
            return self._decision(domain, action_ref, level, AutonomyEffect.CONFIRM, "parent_confirmation_required", score, blast_radius, True, "parent")

        if level == AutonomyLevel.MANUAL:
            return self._decision(domain, action_ref, level, AutonomyEffect.ASK, "manual_level", score, blast_radius, True, "explicit")
        if level == AutonomyLevel.ASSISTED:
            return self._decision(domain, action_ref, level, AutonomyEffect.ASK, "assisted_level", score, blast_radius, True, "explicit")
        if level == AutonomyLevel.SUPERVISED:
            return self._decision(domain, action_ref, level, AutonomyEffect.CONFIRM, "supervised_level", score, blast_radius, True, "normal")

        # Conditional autonomy requires sufficient observed reliability.
        if level == AutonomyLevel.CONDITIONAL:
            if score.evidence < 50 or score.reliability < 0.97 or score.critical_failures:
                return self._decision(domain, action_ref, level, AutonomyEffect.CONFIRM, "conditional_evidence_insufficient", score, blast_radius, True, "normal")
            return self._decision(domain, action_ref, level, AutonomyEffect.AUTONOMOUS, "conditional_requirements_met", score, blast_radius)

        # A4 still uses risk, blast radius and evidence gates.
        if score.evidence < 100 or score.reliability < 0.99 or score.critical_failures:
            return self._decision(domain, action_ref, level, AutonomyEffect.CONFIRM, "high_autonomy_evidence_insufficient", score, blast_radius, True, "normal")

        # Risk of inaction may justify autonomous notification, never permission expansion.
        if risk_of_inaction >= 0.80 and domain in {"reminders", "calendar"}:
            return self._decision(domain, action_ref, level, AutonomyEffect.NOTIFY, "risk_of_inaction", score, blast_radius)

        return self._decision(domain, action_ref, level, AutonomyEffect.AUTONOMOUS, "high_autonomy_requirements_met", score, blast_radius)

    @staticmethod
    def _decision(
        domain: str,
        action_ref: str,
        level: AutonomyLevel,
        effect: AutonomyEffect,
        reason: str,
        score: AutonomyScore,
        blast_radius: BlastRadius,
        confirmation_required: bool = False,
        confirmation_strength: str = "none",
    ) -> AutonomyDecision:
        return AutonomyDecision(
            domain=domain,
            action_ref=action_ref,
            level=level,
            effect=effect,
            confirmation_required=confirmation_required,
            confirmation_strength=confirmation_strength,
            reason=reason,
            score=score.score,
            blast_radius_score=blast_radius.score,
        )
