from importlib.metadata import version

from apiflask import APIFlask

from conjug_api.config import Settings
from conjug_api.infrastructure.database import Database
from conjug_api.infrastructure.probes import ValkeyProbe
from conjug_api.modules.identity.sessions import SessionStore
from conjug_api.modules.system.routes import system
from conjug_api.modules.system.service import ReadinessService


def create_app(
    settings: Settings | None = None,
    database: Database | None = None,
    readiness: ReadinessService | None = None,
    session_store: SessionStore | None = None,
) -> APIFlask:
    resolved_settings = settings or Settings()
    resolved_database = database or Database(resolved_settings.database_url)
    app = APIFlask(
        __name__,
        title="Conjug API",
        version=version("conjug-api"),
        docs_path=None,
    )
    app.config["ENVIRONMENT"] = resolved_settings.environment
    app.extensions["database"] = resolved_database
    app.extensions["session_store"] = session_store or SessionStore.from_url(
        resolved_settings.valkey_url,
        ttl_seconds=resolved_settings.session_ttl_seconds,
    )
    app.extensions["readiness"] = readiness or ReadinessService(
        {
            "database": resolved_database,
            "valkey": ValkeyProbe(resolved_settings.valkey_url),
        }
    )
    app.register_blueprint(system)
    return app
