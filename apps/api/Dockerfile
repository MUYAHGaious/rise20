# RISE 20 API. Runs migrations as the schema owner, then serves as rise20_app.
FROM ghcr.io/astral-sh/uv:0.12.13 AS uv

FROM python:3.14.3-slim
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN useradd --system --uid 10001 rise20
USER rise20
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000

# One worker: live updates and the email loop run inside the process.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --no-proxy-headers --no-server-header"]
