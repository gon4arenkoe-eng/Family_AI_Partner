from dataclasses import dataclass

from .contracts import ComputeRequest, ComputeRoute


@dataclass(slots=True)
class RoutingThresholds:
    route_2_uncertainty: float = 0.50
    route_3_uncertainty: float = 0.72
    verified_error_cost: float = 0.70
    multimodel_error_cost: float = 0.90

class ComputeRouter:
    def __init__(self, thresholds: RoutingThresholds | None = None): self.thresholds = thresholds or RoutingThresholds()
    def select_route(self, r: ComputeRequest) -> ComputeRoute:
        if r.deterministic_available and r.error_cost < .70: return ComputeRoute.ROUTE_0
        if r.error_cost >= self.thresholds.multimodel_error_cost or r.risk >= .90: return ComputeRoute.ROUTE_5
        if r.error_cost >= self.thresholds.verified_error_cost or r.risk >= .72: return ComputeRoute.ROUTE_4
        signal=max(r.uncertainty,r.complexity,r.importance*.75,max(0.0,r.required_quality-0.80)*2.0)
        if signal>=self.thresholds.route_3_uncertainty:return ComputeRoute.ROUTE_3
        if signal>=self.thresholds.route_2_uncertainty:return ComputeRoute.ROUTE_2
        return ComputeRoute.ROUTE_1
    def update_threshold(self,name:str,value:float)->None:
        if not hasattr(self.thresholds,name): raise ValueError(name)
        if not 0<=value<=1: raise ValueError('threshold')
        setattr(self.thresholds,name,value)
