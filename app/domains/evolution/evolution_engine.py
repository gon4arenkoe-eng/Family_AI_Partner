from __future__ import annotations

import uuid

from .contracts import ChangeProposal, ProposalType
from .immutable_boundary import validate_proposal_boundary


class EvolutionEngine:
    """Generates proposals. It cannot validate, authorize or deploy itself."""

    COMPONENT = "evolution_engine"

    def generate_candidate_proposal(
        self,
        *,
        change_type: ProposalType,
        target: str,
        rationale: str,
        payload: dict,
    ) -> ChangeProposal:
        validate_proposal_boundary(
            change_type=change_type,
            target=target,
            payload=payload,
        )
        requires_human = change_type in {
            ProposalType.MODULE_STRUCTURE,
            ProposalType.EVOLUTION_MECHANISM,
        }
        return ChangeProposal(
            proposal_id=str(uuid.uuid4()),
            change_type=change_type,
            target=target,
            generated_by=self.COMPONENT,
            rationale=rationale,
            payload=dict(payload),
            requires_human_approval=requires_human,
            visible_in_audit=True,
        )
