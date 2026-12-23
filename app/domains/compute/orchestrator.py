from .budget import ComputeBudget
from .contracts import ComputePlan, ComputeRequest, ComputeRoute
from .model_registry import ModelRegistry
from .router import ComputeRouter


class NoSufficientComputeRoute(RuntimeError): pass
class ComputeOrchestrator:
    def __init__(self,registry:ModelRegistry,router:ComputeRouter|None=None): self.registry=registry; self.router=router or ComputeRouter()
    def plan(self,r:ComputeRequest,budget:ComputeBudget|None=None)->ComputePlan:
        route=self.router.select_route(r)
        if route==ComputeRoute.ROUTE_0:return ComputePlan(r.task_type,route,(),False,0,5,1,1,reasons=('deterministic sufficient',))
        c=self.registry.candidates(route,r)
        if not c: raise NoSufficientComputeRoute(str(route))
        n=3 if route==ComputeRoute.ROUTE_5 else 2 if route==ComputeRoute.ROUTE_4 else 1
        sel=tuple(c[:n])
        if route in {ComputeRoute.ROUTE_4,ComputeRoute.ROUTE_5} and len(sel)<2: raise NoSufficientComputeRoute('verification requires independent model')
        cost=sum(x.cost_per_request for x in sel)
        if budget: budget.reserve(cost)
        return ComputePlan(r.task_type,route,tuple(x.model_id for x in sel),route in {ComputeRoute.ROUTE_4,ComputeRoute.ROUTE_5},cost,sum(x.expected_latency_ms for x in sel),max(x.expected_quality for x in sel),min(x.reliability for x in sel),tuple(x.model_id for x in c[n:]),('quality/risk before cost','local-first if sufficient'))
