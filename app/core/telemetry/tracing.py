from app.core.config.settings import get_settings


def setup_tracing(app) -> None:
    settings = get_settings()
    if not settings.otel_enabled:
        return

    from opentelemetry import trace
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider

    provider = TracerProvider(
        resource=Resource.create({"service.name": settings.app_name})
    )
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app)
