FROM python:3.15-slim AS dependencies
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache

FROM python:3.15-slim
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=dependencies /app/.venv /app/.venv
COPY common/*.py ./common/
COPY knowledge/*.md ./knowledge/
COPY main.py fetch_nasa_data.py ingest.py mcp_filesystem.py ./
USER 10001:10001
ENTRYPOINT ["python", "main.py"]
