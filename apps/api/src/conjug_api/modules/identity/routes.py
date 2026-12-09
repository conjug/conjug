from typing import cast

from apiflask import APIBlueprint, abort
from flask import Response, current_app, jsonify, request

from conjug_api.modules.identity.authentication import (
    AuthenticatedAccount,
    AuthenticationService,
    LoginThrottledError,
)
from conjug_api.modules.identity.schemas import (
    AccountResponse,
    CsrfHeaders,
    LoginRequest,
    SessionResponse,
)
from conjug_api.modules.identity.sessions import SessionBackendError, SessionCreationError
from conjug_api.modules.identity.throttling import LoginThrottleBackendError

identity = APIBlueprint("identity", __name__, url_prefix="/identity")


@identity.after_request
def prevent_authentication_response_caching(response: Response) -> Response:
    response.headers["Cache-Control"] = "no-store"
    return response


@identity.post("/session")
@identity.input(LoginRequest, arg_name="login_request")
@identity.output(SessionResponse, status_code=201)
@identity.doc(
    responses={
        401: "The credentials are invalid.",
        429: "Too many authentication attempts.",
        503: "Session storage is unavailable.",
    }
)
def create_session(login_request: LoginRequest) -> Response:
    authentication = _authentication_service()
    try:
        result = authentication.login(login_request.email, login_request.password)
    except LoginThrottledError as error:
        abort(
            429,
            "Too many authentication attempts.",
            headers={"Retry-After": str(error.retry_after_seconds)},
        )
    except SessionBackendError, SessionCreationError, LoginThrottleBackendError:
        abort(503, "Authentication is temporarily unavailable.")
    if result is None:
        abort(401, "Invalid email or password.")

    response = jsonify(_session_response(result.account).model_dump(mode="json"))
    response.status_code = 201
    _set_session_cookies(
        response,
        result.session.token,
        result.session.csrf_token,
        result.session.ttl_seconds,
    )
    return response


@identity.get("/session")
@identity.output(SessionResponse)
@identity.doc(responses={401: "No active session.", 503: "Session storage is unavailable."})
def get_session() -> Response:
    token = request.cookies.get(_session_cookie_name())
    if token is None:
        abort(401, "Authentication required.")
    try:
        account = _authentication_service().authenticate(token)
    except SessionBackendError:
        abort(503, "Authentication is temporarily unavailable.")
    if account is None:
        response = jsonify({"message": "Authentication required."})
        response.status_code = 401
        _delete_session_cookies(response)
        return response
    return jsonify(_session_response(account).model_dump(mode="json"))


@identity.delete("/session")
@identity.input(CsrfHeaders, location="headers", arg_name="csrf_headers")
@identity.doc(
    responses={
        204: "The session was revoked.",
        401: "No active session.",
        403: "The CSRF token is invalid.",
        503: "Session storage is unavailable.",
    }
)
def delete_session(csrf_headers: CsrfHeaders) -> Response:
    token = request.cookies.get(_session_cookie_name())
    if token is None:
        abort(401, "Authentication required.")
    if csrf_headers.x_csrf_token is None:
        abort(403, "Invalid CSRF token.")
    try:
        revoked = _authentication_service().logout(token, csrf_headers.x_csrf_token)
    except SessionBackendError:
        abort(503, "Authentication is temporarily unavailable.")
    if not revoked:
        abort(403, "Invalid CSRF token.")
    response = Response(status=204)
    _delete_session_cookies(response)
    return response


def _authentication_service() -> AuthenticationService:
    return cast(AuthenticationService, current_app.extensions["authentication"])


def _session_response(account: AuthenticatedAccount) -> SessionResponse:
    return SessionResponse(
        account=AccountResponse(
            id=account.id,
            email=account.email,
            pseudonym=account.pseudonym,
            email_verified=account.email_verified,
        )
    )


def _set_session_cookies(
    response: Response,
    token: str,
    csrf_token: str,
    ttl_seconds: int,
) -> None:
    _set_cookie(response, _session_cookie_name(), token, ttl_seconds, httponly=True)
    _set_cookie(response, _csrf_cookie_name(), csrf_token, ttl_seconds, httponly=False)


def _delete_session_cookies(response: Response) -> None:
    _delete_cookie(response, _session_cookie_name(), httponly=True)
    _delete_cookie(response, _csrf_cookie_name(), httponly=False)


def _set_cookie(
    response: Response,
    name: str,
    value: str,
    ttl_seconds: int,
    *,
    httponly: bool,
) -> None:
    response.set_cookie(
        name,
        value,
        max_age=ttl_seconds,
        path="/",
        secure=_secure_cookies(),
        httponly=httponly,
        samesite="Lax",
    )


def _delete_cookie(response: Response, name: str, *, httponly: bool) -> None:
    response.delete_cookie(
        name,
        path="/",
        secure=_secure_cookies(),
        httponly=httponly,
        samesite="Lax",
    )


def _session_cookie_name() -> str:
    return cast(str, current_app.config["AUTH_SESSION_COOKIE_NAME"])


def _csrf_cookie_name() -> str:
    return cast(str, current_app.config["AUTH_CSRF_COOKIE_NAME"])


def _secure_cookies() -> bool:
    return cast(bool, current_app.config["AUTH_COOKIE_SECURE"])
