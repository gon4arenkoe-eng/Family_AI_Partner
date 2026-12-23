from dataclasses import asdict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.security.internal_api import require_internal_api_key

from .budget import ComputeBudget, ComputeBudgetExceeded
from .contracts import ComputeRequest, ModelSpec
from .model_registry import ModelRegistry
from .orchestrator import ComputeOrchestrator, NoSufficientComputeRoute

router=APIRouter(prefix='/api/v1/compute',tags=['compute'],dependencies=[Depends(require_internal_api_key)])
def registry():
    return ModelRegistry([
        ModelSpec('local-fast','local','1',frozenset({'FAST_RESPONSE'}),frozenset({'text'}),8192,.001,200,.76,.97,True),
        ModelSpec('standard-a','provider_a','1',frozenset({'REASONING_CAPABILITY'}),frozenset({'text'}),32768,.02,1000,.88,.98,False),
        ModelSpec('standard-b','provider_b','1',frozenset({'REASONING_CAPABILITY'}),frozenset({'text'}),32768,.025,1100,.89,.985,False),
        ModelSpec('deep-a','provider_a','1',frozenset({'REASONING_CAPABILITY','DEEP_REASONING'}),frozenset({'text'}),65536,.08,2500,.95,.99,False)])
class RouteRequest(BaseModel):
    task_type:str;required_quality:float=Field(.70,ge=0,le=1);required_reliability:float=Field(.90,ge=0,le=1);uncertainty:float=Field(.20,ge=0,le=1);complexity:float=Field(.30,ge=0,le=1);error_cost:float=Field(.20,ge=0,le=1);importance:float=Field(.50,ge=0,le=1);risk:float=Field(.20,ge=0,le=1);cost_budget:float=Field(1.0,gt=0);latency_budget_ms:int=Field(10000,gt=0);deterministic_available:bool=False;privacy_requires_local:bool=False
@router.post('/route')
async def route_compute(p:RouteRequest):
    try:return asdict(ComputeOrchestrator(registry()).plan(ComputeRequest(**p.model_dump()),ComputeBudget('request',p.cost_budget)))
    except (ComputeBudgetExceeded,NoSufficientComputeRoute) as e:raise HTTPException(status_code=409,detail=str(e)) from e
@router.get('/models')
async def list_models():return [asdict(m) for m in registry().list()]
@router.get('/budget')
async def budget_contract():return {'metric':'cost_per_successful_outcome','policy':'quality/reliability/risk constraints precede cost optimization'}
