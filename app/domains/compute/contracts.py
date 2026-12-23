from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class ComputeRoute(StrEnum):
    ROUTE_0='ROUTE_0'; ROUTE_1='ROUTE_1'; ROUTE_2='ROUTE_2'; ROUTE_3='ROUTE_3'; ROUTE_4='ROUTE_4'; ROUTE_5='ROUTE_5'

@dataclass(frozen=True, slots=True)
class ComputeRequest:
    task_type: str
    required_quality: float = 0.70
    required_reliability: float = 0.90
    uncertainty: float = 0.20
    complexity: float = 0.30
    error_cost: float = 0.20
    importance: float = 0.50
    risk: float = 0.20
    latency_budget_ms: int = 10000
    cost_budget: float = 1.0
    privacy_requires_local: bool = False
    deterministic_available: bool = False
    capabilities_required: frozenset[str] = frozenset()

@dataclass(frozen=True, slots=True)
class ModelSpec:
    model_id: str; provider: str; version: str
    capabilities: frozenset[str]; modalities: frozenset[str]
    context_limit: int; cost_per_request: float; expected_latency_ms: int
    expected_quality: float; reliability: float; privacy_local: bool
    available: bool = True
    supported_tasks: frozenset[str] = frozenset({'*'})

@dataclass(frozen=True, slots=True)
class ComputePlan:
    task_type: str; route: ComputeRoute; model_ids: tuple[str, ...]
    verification_required: bool; expected_cost: float; expected_latency_ms: int
    expected_quality: float; expected_reliability: float
    fallback_model_ids: tuple[str, ...] = (); reasons: tuple[str, ...] = ()

@dataclass(frozen=True, slots=True)
class ComputeOutcome:
    successful: bool; quality_score: float; latency_ms: int; cost: float
    error_cost_actual: float = 0.0
    resource_usage: dict[str, float] = field(default_factory=dict)
    downstream_impact: float = 0.0
