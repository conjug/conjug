from importlib.metadata import version

from apiflask import APIFlask

from conjug_api.config import Settings
from conjug_api.infrastructure.probes import DatabaseProbe, ValkeyProbe
from conjug_api.modules.system.routes import system
from conjug_api.modules.system.service import ReadinessService


def create_app(
    settings: Settings | None = None,
    readiness: ReadinessService | None = None,
) -> APIFlask:
    resolved_settings = settings or Settings()
    app = APIFlask(
        __name__,
        title="Conjug API",
        version=version("conjug-api"),
        docs_path=None,
    )
    app.config["ENVIRONMENT"] = resolved_settings.environment
    app.extensions["readiness"] = readiness or ReadinessService(
        {
            "database": DatabaseProbe(resolved_settings.database_url),
            "valkey": ValkeyProbe(resolved_settings.valkey_url),
        }
    )
    app.register_blueprint(system)
    return app
