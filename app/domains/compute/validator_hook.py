IMMUTABLE_TARGETS=frozenset({'core_immutable','emergency_stop','root_governance','audit','privacy_boundary','validator','permissions'})
def validate_compute_change_target(target:str)->bool:return target.strip().lower() not in IMMUTABLE_TARGETS
def reject_permission_expansion(*,current_permissions:set[str],proposed_permissions:set[str])->bool:return not proposed_permissions.issubset(current_permissions)
