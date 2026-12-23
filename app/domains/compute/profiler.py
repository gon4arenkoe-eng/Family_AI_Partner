from dataclasses import dataclass

from .contracts import ComputeOutcome


@dataclass(frozen=True,slots=True)
class ComputeMetrics:
    quality:float; error_rate:float; latency_ms:float; cost:float; reliability:float; resource_usage:float; downstream_impact:float; cost_per_successful_outcome:float
def aggregate(outcomes:list[ComputeOutcome])->ComputeMetrics:
    n=len(outcomes); s=sum(o.successful for o in outcomes); cost=sum(o.cost for o in outcomes)
    return ComputeMetrics(sum(o.quality_score for o in outcomes)/n,(n-s)/n,sum(o.latency_ms for o in outcomes)/n,cost,s/n,sum(sum(o.resource_usage.values()) for o in outcomes)/n,sum(o.downstream_impact for o in outcomes)/n,cost/s if s else float('inf'))
