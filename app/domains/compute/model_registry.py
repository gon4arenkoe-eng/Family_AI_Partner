from .contracts import ComputeRequest, ComputeRoute

REQ={ComputeRoute.ROUTE_0:frozenset(),ComputeRoute.ROUTE_1:frozenset({'FAST_RESPONSE'}),ComputeRoute.ROUTE_2:frozenset({'REASONING_CAPABILITY'}),ComputeRoute.ROUTE_3:frozenset({'DEEP_REASONING'}),ComputeRoute.ROUTE_4:frozenset({'REASONING_CAPABILITY'}),ComputeRoute.ROUTE_5:frozenset({'REASONING_CAPABILITY'})}
class ModelRegistry:
    def __init__(self,models=()): self._models={m.model_id:m for m in models}
    def list(self): return tuple(self._models.values())
    def candidates(self,route:ComputeRoute,r:ComputeRequest):
        required=REQ[route]|r.capabilities_required; out=[]
        for m in self._models.values():
            if not m.available: continue
            if r.privacy_requires_local and not m.privacy_local: continue
            if required and not required.issubset(m.capabilities): continue
            if '*' not in m.supported_tasks and r.task_type not in m.supported_tasks: continue
            if m.expected_quality<r.required_quality or m.reliability<r.required_reliability or m.expected_latency_ms>r.latency_budget_ms: continue
            out.append(m)
        out.sort(key=lambda m:(not m.privacy_local,m.cost_per_request/max(m.reliability*m.expected_quality,.0001),m.expected_latency_ms))
        return out
