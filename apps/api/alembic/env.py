from sqlalchemy import create_engine, pool

from alembic import context
from conjug_api.config import Settings
from conjug_api.modules.identity.models import Account

target_metadata = Account.metadata
autogenerate_plugins = ["alembic.autogenerate.*", "alembic.ext.checkconstraint_byname"]


def run_migrations_offline() -> None:
    context.configure(
        url=Settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_server_default=True,
        compare_type=True,
        autogenerate_plugins=autogenerate_plugins,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(Settings().database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_server_default=True,
            compare_type=True,
            autogenerate_plugins=autogenerate_plugins,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
