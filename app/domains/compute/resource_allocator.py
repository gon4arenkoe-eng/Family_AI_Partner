from dataclasses import dataclass


@dataclass(frozen=True,slots=True)
class ResourceSnapshot:cpu_free_ratio:float;ram_free_ratio:float;gpu_free_ratio:float=0;api_quota_free_ratio:float=1
def can_allocate(s,critical=False):return s.cpu_free_ratio>=(.1 if critical else .2) and s.ram_free_ratio>=(.1 if critical else .2)
