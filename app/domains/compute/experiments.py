from dataclasses import dataclass
from enum import StrEnum

from .profiler import ComputeMetrics
from .router import ComputeRouter


class ExperimentState(StrEnum): DRAFT='draft';VALIDATED='validated';SHADOW='shadow';CANARY='canary';PRODUCTION='production';REJECTED='rejected';ROLLED_BACK='rolled_back'
@dataclass(slots=True)
class ThresholdCandidate:
    threshold_name:str; old_value:float; new_value:float; state:ExperimentState=ExperimentState.DRAFT; validator_ref:str|None=None
class ComputeExperimentEngine:
    def validate(self,c:ThresholdCandidate,*,baseline:ComputeMetrics,proposed:ComputeMetrics,independent_validator_approved:bool,validator_ref:str)->bool:
        ok=independent_validator_approved and proposed.quality>=baseline.quality and proposed.reliability>=baseline.reliability and proposed.error_rate<=baseline.error_rate and proposed.cost_per_successful_outcome<baseline.cost_per_successful_outcome
        c.validator_ref=validator_ref;c.state=ExperimentState.VALIDATED if ok else ExperimentState.REJECTED;return ok
    def shadow(self,c):
        if c.state!=ExperimentState.VALIDATED:raise ValueError('validate first')
        c.state=ExperimentState.SHADOW
    def canary(self,c):
        if c.state!=ExperimentState.SHADOW:raise ValueError('shadow first')
        c.state=ExperimentState.CANARY
    def promote(self,c,router:ComputeRouter):
        if c.state!=ExperimentState.CANARY:raise ValueError('canary first')
        router.update_threshold(c.threshold_name,c.new_value);c.state=ExperimentState.PRODUCTION
    def rollback(self,c,router:ComputeRouter): router.update_threshold(c.threshold_name,c.old_value);c.state=ExperimentState.ROLLED_BACK
