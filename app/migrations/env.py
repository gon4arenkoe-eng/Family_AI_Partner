import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config.settings import get_settings
from app.core.db import models  # noqa: F401
from app.core.db.base import Base
from app.domains.action import models as action_models  # noqa: F401
from app.domains.app_shell import models as app_shell_models  # noqa: F401
from app.domains.decision import models as decision_models  # noqa: F401
from app.domains.economic import models as economic_models  # noqa: F401
from app.domains.evolution import models as evolution_models  # noqa: F401
from app.domains.family_state import models as family_state_models  # noqa: F401
from app.domains.goals import models as goals_models  # noqa: F401
from app.domains.governance import models as governance_models  # noqa: F401
from app.domains.identity import models as identity_models  # noqa: F401
from app.domains.learning import models as learning_models  # noqa: F401
from app.domains.memory import models as memory_models  # noqa: F401
from app.domains.perception import models as perception_models  # noqa: F401
from app.domains.validation import models as validation_models  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.database_url)
target_metadata = Base.metadata


def do_run_migrations(connection):
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations():
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


def run_migrations_online():
    asyncio.run(run_async_migrations())


def run_migrations_offline():
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
