def optimize_compute_graph(deps):
    rem={k:set(v) for k,v in deps.items()};done=set();waves=[]
    while rem:
        ready=sorted(k for k,v in rem.items() if v.issubset(done))
        if not ready:raise ValueError('cycle')
        waves.append(tuple(ready));done.update(ready)
        for k in ready:rem.pop(k)
    return tuple(waves)
def compute_utility(*,expected_result_value,compute_cost,latency_cost,expected_error_cost,risk_cost,resource_cost):return expected_result_value-compute_cost-latency_cost-expected_error_cost-risk_cost-resource_cost
