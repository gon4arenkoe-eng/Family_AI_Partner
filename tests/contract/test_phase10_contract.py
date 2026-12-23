from pathlib import Path


def test_required_files():
    req=['orchestrator.py','router.py','model_registry.py','gateway.py','optimizer.py','context_optimizer.py','resource_allocator.py','scheduler.py','profiler.py','experiments.py','validator_hook.py','emergency_mode.py','api.py']
    assert not [x for x in req if not (Path('app/domains/compute')/x).is_file()]
def test_api_contract():
    t=Path('app/domains/compute/api.py').read_text(encoding='utf-8');assert "prefix='/api/v1/compute'" in t and "@router.post('/route')" in t
