from .models import HierarchyLevel

ORDER = {
    HierarchyLevel.L0_STABILITY: 0,
    HierarchyLevel.L1_LONG_TERM_INTEREST: 1,
    HierarchyLevel.L2_STRATEGIC_GOAL: 2,
    HierarchyLevel.L3_PROJECT: 3,
    HierarchyLevel.L4_TASK: 4,
}


def level_rank(level: HierarchyLevel) -> int:
    return ORDER[level]
