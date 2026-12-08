FROM python:3.14-slim-trixie AS runtime

COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /uvx /bin/

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN groupadd --system conjug && useradd --system --gid conjug --home /app conjug

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY src ./src
COPY alembic ./alembic
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-editable

USER conjug

EXPOSE 5000

CMD ["gunicorn", "--no-control-socket", "--bind=0.0.0.0:5000", "conjug_api.wsgi:app"]
