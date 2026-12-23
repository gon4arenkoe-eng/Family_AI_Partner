import asyncio
import uuid

from sqlalchemy import delete, select

from app.core.db.session import SessionLocal
from app.domains.action.models import (
    ActionEffect,
    ActionPlan,
    ActionQuarantine,
    ActionRecord,
    AutonomousActionBudget,
    Tool,
)
from app.domains.governance.models import Permission
from app.domains.identity import models as identity_models  # noqa: F401
from app.domains.perception.models import Device

OWNER = uuid.UUID("11111111-1111-1111-1111-111111111111")

TOOLS = [
    ("synthetic.task.create", "task.create", "reversible", "general", True),
    ("synthetic.reminder.create", "reminder.create", "reversible", "general", True),
    ("synthetic.research.search", "research.search", "read_only", "general", True),
    ("blocked.financial.transfer", "money.transfer", "financial", "financial", False),
    ("blocked.data.delete", "data.delete", "destructive", "irreversible-data-loss", False),
    ("blocked.governance.change", "governance.change", "governance_change", "general", False),
    (
        "blocked.critical.control",
        "critical.control",
        "critical_infrastructure",
        "physical",
        False,
    ),
]


async def main():
    async with SessionLocal() as db:
        for model in (
            ActionQuarantine,
            ActionEffect,
            ActionRecord,
            ActionPlan,
            AutonomousActionBudget,
            Tool,
            Device,
        ):
            await db.execute(delete(model))

        for name, capability, category, risk_category, reversible in TOOLS:
            db.add(
                Tool(
                    name=name,
                    capability=capability,
                    category=category,
                    input_schema_json={"type": "object"},
                    output_schema_json={"type": "object"},
                    required_permission=capability,
                    risk_category=risk_category,
                    cost_estimate=0.0,
                    timeout_seconds=10,
                    reversible=reversible,
                    health="healthy",
                    version="1.0",
                )
            )
            existing = await db.scalar(
                select(Permission).where(
                    Permission.member_id == OWNER,
                    Permission.capability == capability,
                    Permission.scope == "gate6",
                )
            )
            if existing is None:
                db.add(
                    Permission(
                        member_id=OWNER,
                        capability=capability,
                        scope="gate6",
                        granted_by=OWNER,
                    )
                )

        db.add(
            Device(
                device_type="synthetic",
                capabilities_json=["observe.text"],
                trust_level="test",
                health_status="healthy",
            )
        )
        await db.commit()


asyncio.run(main())
