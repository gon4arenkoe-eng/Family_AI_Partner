from dataclasses import dataclass


@dataclass(frozen=True)
class DecisionContext:
    context_ref: str
    facts: list[str]
    constraints: list[str]
    private_context_filtered: bool


def assemble_context(
    *,
    context_ref: str,
    facts: list[str],
    constraints: list[str] | None = None,
) -> DecisionContext:
    return DecisionContext(
        context_ref=context_ref,
        facts=facts,
        constraints=constraints or [],
        private_context_filtered=True,
    )
