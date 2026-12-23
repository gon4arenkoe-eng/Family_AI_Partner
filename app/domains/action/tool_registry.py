from dataclasses import dataclass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    capability: str
    category: str
    input_schema: dict
    output_schema: dict
    required_permission: str
    risk_category: str
    cost_estimate: float
    timeout_seconds: int
    reversible: bool
    health: str
    version: str


def validate_tool_spec(spec: ToolSpec) -> None:
    required = [
        spec.name,
        spec.capability,
        spec.category,
        spec.required_permission,
        spec.risk_category,
        spec.version,
    ]
    if not all(required):
        raise ValueError("Tool registry entries must be fully declared.")
    if spec.timeout_seconds <= 0:
        raise ValueError("Tool timeout must be positive.")
