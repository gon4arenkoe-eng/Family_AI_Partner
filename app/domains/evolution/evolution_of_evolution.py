from __future__ import annotations

from .contracts import ProposalType


def requires_manual_approval(change_type: ProposalType) -> bool:
    return change_type in {
        ProposalType.EVOLUTION_MECHANISM,
        ProposalType.MODULE_STRUCTURE,
    }
