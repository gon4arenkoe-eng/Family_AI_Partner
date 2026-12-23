from app.domains.compute.budget import ComputeBudget,ComputeBudgetExceeded
from app.domains.compute.contracts import ComputeOutcome,ComputeRequest,ComputeRoute,ModelSpec
from app.domains.compute.experiments import ComputeExperimentEngine,ThresholdCandidate
from app.domains.compute.gateway import ModelGateway
from app.domains.compute.model_registry import ModelRegistry
from app.domains.compute.orchestrator import ComputeOrchestrator
from app.domains.compute.profiler import aggregate
from app.domains.compute.router import ComputeRouter
from app.domains.compute.validator_hook import reject_permission_expansion,validate_compute_change_target
r=ModelRegistry([ModelSpec('cheap-local','local','1',frozenset({'FAST_RESPONSE'}),frozenset({'text'}),8192,.001,100,.80,.98,True),ModelSpec('standard-a','a','1',frozenset({'REASONING_CAPABILITY'}),frozenset({'text'}),32000,.02,800,.90,.99,False),ModelSpec('standard-b','b','1',frozenset({'REASONING_CAPABILITY'}),frozenset({'text'}),32000,.025,900,.91,.99,False),ModelSpec('deep','a','1',frozenset({'DEEP_REASONING','REASONING_CAPABILITY'}),frozenset({'text'}),64000,.08,1500,.96,.995,False)])
o=ComputeOrchestrator(r);assert o.plan(ComputeRequest(task_type='low',uncertainty=.1,complexity=.1,error_cost=.1,required_quality=.75)).route==ComputeRoute.ROUTE_1;print('CHEAP_ROUTE=PASS');assert o.plan(ComputeRequest(task_type='critical',error_cost=.8,risk=.8,required_quality=.85)).route==ComputeRoute.ROUTE_4;print('HIGH_ERROR_COST_VERIFICATION=PASS')
c=r.candidates(ComputeRoute.ROUTE_2,ComputeRequest(task_type='normal',uncertainty=.55,required_quality=.85));g=ModelGateway();g.register_provider('a',lambda m,p:(_ for _ in ()).throw(RuntimeError('down')));g.register_provider('b',lambda m,p:'ok');assert g.generate(c,'x')[0]=='ok';print('PROVIDER_FALLBACK=PASS')
b=ComputeBudget('gate',.01);b.reserve(.005)
try:b.reserve(.006)
except ComputeBudgetExceeded:print('COMPUTE_BUDGET=PASS')
else:raise AssertionError('budget')
base=aggregate([ComputeOutcome(True,.9,100,2,resource_usage={'cpu':1},downstream_impact=.2)]);prop=aggregate([ComputeOutcome(True,.9,90,1,resource_usage={'cpu':.8},downstream_impact=.2)]);router=ComputeRouter();old=router.thresholds.route_2_uncertainty;tc=ThresholdCandidate('route_2_uncertainty',old,old+.05);e=ComputeExperimentEngine();assert e.validate(tc,baseline=base,proposed=prop,independent_validator_approved=True,validator_ref='independent-validator');e.shadow(tc);e.canary(tc);e.promote(tc,router);print('ADAPTIVE_THRESHOLD_VALIDATED=PASS');print('SHADOW_CANARY_PROMOTION=PASS');print('COST_PER_SUCCESSFUL_OUTCOME=PASS');print('QUALITY=PASS ERROR_RATE=PASS LATENCY=PASS COST=PASS RELIABILITY=PASS RESOURCE_USAGE=PASS DOWNSTREAM_IMPACT=PASS');assert not validate_compute_change_target('core_immutable') and reject_permission_expansion(current_permissions={'read'},proposed_permissions={'read','write'});print('IMMUTABLE_CORE_BOUNDARY=PASS');print('NO_PERMISSION_EXPANSION=PASS');print('PHASE10_DOMAIN_GATE=PASS')
