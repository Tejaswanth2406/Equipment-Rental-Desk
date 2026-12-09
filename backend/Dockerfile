FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install locked production dependencies.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy the backend application and database migrations.
COPY backend ./backend
COPY alembic.ini ./

# Make the virtual environment and application importable.
ENV PATH="/app/.venv/bin:$PATH"
ENV PYTHONPATH="/app/backend"

EXPOSE 8000

# Apply migrations, then start the API server.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
