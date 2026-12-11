from importlib.metadata import version

from apiflask import APIFlask

from conjug_api.config import Settings
from conjug_api.infrastructure.database import Database
from conjug_api.infrastructure.probes import ValkeyProbe
from conjug_api.modules.identity.authentication import AuthenticationService
from conjug_api.modules.identity.routes import identity
from conjug_api.modules.identity.sessions import SessionStore
from conjug_api.modules.identity.throttling import LoginThrottle
from conjug_api.modules.linguistics.reader import LinguisticReader
from conjug_api.modules.linguistics.routes import linguistics
from conjug_api.modules.system.routes import system
from conjug_api.modules.system.service import ReadinessService


def create_app(
    settings: Settings | None = None,
    database: Database | None = None,
    readiness: ReadinessService | None = None,
    session_store: SessionStore | None = None,
    login_throttle: LoginThrottle | None = None,
    authentication: AuthenticationService | None = None,
    linguistic_reader: LinguisticReader | None = None,
) -> APIFlask:
    resolved_settings = settings or Settings()
    resolved_database = database or Database(resolved_settings.database_url)
    app = APIFlask(
        __name__,
        title="Conjug API",
        version=version("conjug-api"),
        docs_path=None,
    )
    production = resolved_settings.environment == "production"
    app.config["ENVIRONMENT"] = resolved_settings.environment
    app.config["AUTH_COOKIE_SECURE"] = production
    app.config["AUTH_SESSION_COOKIE_NAME"] = "__Host-id" if production else "id"
    app.config["AUTH_CSRF_COOKIE_NAME"] = "__Host-csrf" if production else "csrf"
    app.extensions["database"] = resolved_database
    resolved_session_store = session_store or SessionStore.from_url(
        resolved_settings.valkey_url,
        ttl_seconds=resolved_settings.session_ttl_seconds,
    )
    resolved_login_throttle = login_throttle or LoginThrottle.from_url(
        resolved_settings.valkey_url,
        attempt_limit=resolved_settings.login_attempt_limit,
        window_seconds=resolved_settings.login_attempt_window_seconds,
    )
    app.extensions["session_store"] = resolved_session_store
    app.extensions["login_throttle"] = resolved_login_throttle
    app.extensions["authentication"] = authentication or AuthenticationService(
        resolved_database,
        resolved_session_store,
        resolved_login_throttle,
        legacy_password_secret=resolved_settings.legacy_password_secret.get_secret_value(),
    )
    app.extensions["linguistic_reader"] = linguistic_reader or LinguisticReader(
        resolved_database.engine
    )
    app.extensions["readiness"] = readiness or ReadinessService(
        {
            "database": resolved_database,
            "valkey": ValkeyProbe(resolved_settings.valkey_url),
        }
    )
    app.register_blueprint(identity)
    app.register_blueprint(linguistics)
    app.register_blueprint(system)
    return app
