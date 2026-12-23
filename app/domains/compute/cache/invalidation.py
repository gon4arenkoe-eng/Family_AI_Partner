VOLATILE_TASK_TTLS={'weather':60,'market_price':15,'device_state':5,'availability':30}
def ttl_for(task_type,stable_default=3600):return VOLATILE_TASK_TTLS.get(task_type,stable_default)
