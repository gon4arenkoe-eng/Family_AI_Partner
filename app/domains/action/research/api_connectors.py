def read_only_api_query(resource: str) -> dict:
    return {"resource": resource, "mode": "read_only", "status": "synthetic"}
