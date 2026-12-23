import json

from fastapi import FastAPI, Response
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.routes import router as v1_router
from app.core.config.settings import get_settings
from app.core.db.session import SessionLocal
from app.core.telemetry.correlation import CorrelationIdMiddleware
from app.core.telemetry.metrics import MetricsMiddleware
from app.core.telemetry.tracing import setup_tracing
from app.domains.action.api import router as action_router
from app.domains.app_shell.api import router as app_shell_router
from app.domains.autonomy.api import router as autonomy_router
from app.domains.compute.api import router as compute_router
from app.domains.decision.api import router as decision_router
from app.domains.economic.api import router as economic_router
from app.domains.evolution.api import router as evolution_router
from app.domains.family_state.api import router as family_state_router
from app.domains.goals.api import router as goals_router
from app.domains.governance.api import router as governance_router
from app.domains.identity.api import router as identity_router
from app.domains.identity.auth_api import router as auth_router
from app.domains.learning.api import router as learning_router
from app.domains.memory.api import router as memory_router
from app.domains.perception.api import router as perception_router
from app.domains.privacy.api import router as privacy_router
from app.domains.validation.api import router as validation_router

settings = get_settings()
app = FastAPI(
    title="Family AI Partner",
    version=settings.app_version,
)

app.add_middleware(CorrelationIdMiddleware)
app.add_middleware(MetricsMiddleware)
app.include_router(v1_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(identity_router, prefix="/api/v1")
app.include_router(learning_router, prefix="/api/v1")
app.include_router(validation_router, prefix="/api/v1")
app.include_router(privacy_router, prefix="/api/v1")
app.include_router(governance_router, prefix="/api/v1")
app.include_router(goals_router, prefix="/api/v1")
app.include_router(decision_router, prefix="/api/v1")
app.include_router(family_state_router, prefix="/api/v1")
app.include_router(action_router, prefix="/api/v1")
app.include_router(app_shell_router, prefix="/api/v1")
app.include_router(perception_router, prefix="/api/v1")
app.include_router(memory_router, prefix="/api/v1")
app.include_router(compute_router)
app.include_router(autonomy_router)
app.include_router(evolution_router)
app.include_router(economic_router, prefix="/api/v1")

app.mount("/app", StaticFiles(directory="app/ui", html=True), name="family-app")


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/app/")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/health/live")
async def live():
    return {"status": "alive"}


@app.get("/health/ready")
async def ready():
    checks = {
        "database": False,
        "redis": False,
    }

    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        checks["database"] = True
    except SQLAlchemyError:
        checks["database"] = False

    redis = Redis.from_url(settings.redis_url)

    try:
        checks["redis"] = bool(await redis.ping())
    except RedisError:
        checks["redis"] = False
    finally:
        await redis.aclose()

    status = "ready" if all(checks.values()) else "not_ready"
    code = 200 if status == "ready" else 503

    return Response(
        content=json.dumps(
            {
                "status": status,
                "checks": checks,
            }
        ),
        status_code=code,
        media_type="application/json",
    )


@app.get("/metrics")
async def metrics():
    return Response(
        generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


setup_tracing(app)
