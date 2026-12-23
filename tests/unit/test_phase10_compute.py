from app.domains.compute.budget import ComputeBudget, ComputeBudgetExceeded
from app.domains.compute.contracts import ComputeOutcome, ComputeRequest, ComputeRoute, ModelSpec
from app.domains.compute.experiments import ComputeExperimentEngine, ExperimentState, ThresholdCandidate
from app.domains.compute.gateway import ModelGateway
from app.domains.compute.model_registry import ModelRegistry
from app.domains.compute.orchestrator import ComputeOrchestrator
from app.domains.compute.profiler import aggregate
from app.domains.compute.router import ComputeRouter
from app.domains.compute.validator_hook import reject_permission_expansion, validate_compute_change_target


def reg():return ModelRegistry([ModelSpec('cheap-local','local','1',frozenset({'FAST_RESPONSE'}),frozenset({'text'}),8192,.001,100,.80,.98,True),ModelSpec('standard-a','a','1',frozenset({'REASONING_CAPABILITY'}),frozenset({'text'}),32000,.02,800,.90,.99,False),ModelSpec('standard-b','b','1',frozenset({'REASONING_CAPABILITY'}),frozenset({'text'}),32000,.025,900,.91,.99,False),ModelSpec('deep','a','1',frozenset({'DEEP_REASONING','REASONING_CAPABILITY'}),frozenset({'text'}),64000,.08,1500,.96,.995,False)])
def test_low_error_cost_uses_cheap_route():
    p=ComputeOrchestrator(reg()).plan(ComputeRequest(task_type='classify',uncertainty=.1,complexity=.1,error_cost=.1,required_quality=.75));assert p.route==ComputeRoute.ROUTE_1 and p.model_ids==('cheap-local',)
def test_high_error_cost_forces_verified_route():
    p=ComputeOrchestrator(reg()).plan(ComputeRequest(task_type='critical',error_cost=.8,risk=.8,required_quality=.85));assert p.route==ComputeRoute.ROUTE_4 and p.verification_required and len(p.model_ids)==2
def test_provider_failure_fallback():
    c=reg().candidates(ComputeRoute.ROUTE_2,ComputeRequest(task_type='normal',uncertainty=.55,required_quality=.85));g=ModelGateway();g.register_provider('a',lambda m,p:(_ for _ in ()).throw(RuntimeError('down')));g.register_provider('b',lambda m,p:'ok');assert g.generate(c,'x')==('ok','standard-b')
def test_budget_enforced():
    b=ComputeBudget('x',.01);b.reserve(.005)
    try:b.reserve(.006)
    except ComputeBudgetExceeded:return
    raise AssertionError('budget did not block')
def test_metrics_and_threshold_validation():
    base=aggregate([ComputeOutcome(True,.9,100,2)]);prop=aggregate([ComputeOutcome(True,.9,90,1)]);r=ComputeRouter();old=r.thresholds.route_2_uncertainty;c=ThresholdCandidate('route_2_uncertainty',old,old+.05);e=ComputeExperimentEngine();assert e.validate(c,baseline=base,proposed=prop,independent_validator_approved=True,validator_ref='phase9');e.shadow(c);e.canary(c);e.promote(c,r);assert c.state==ExperimentState.PRODUCTION and prop.cost_per_successful_outcome<base.cost_per_successful_outcome
def test_boundaries():
    assert not validate_compute_change_target('core_immutable');assert not validate_compute_change_target('validator');assert reject_permission_expansion(current_permissions={'read'},proposed_permissions={'read','write'})
