FROM python:3.12-slim AS dependencies
COPY requirements.txt /tmp/requirements.txt
RUN --mount=type=bind,from=ghcr.io/astral-sh/uv:0.11.26,source=/uv,target=/bin/uv \
    --mount=type=cache,target=/root/.cache/uv \
    UV_LINK_MODE=copy UV_HTTP_TIMEOUT=180 uv pip install --system --no-build -r /tmp/requirements.txt && \
    uv pip check --system

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY --from=dependencies /usr/local/ /usr/local/
RUN useradd -m -u 10001 app && mkdir data && chown app data
COPY api api
COPY connectors connectors
COPY embedding embedding
COPY processing processing
COPY search search
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER app
EXPOSE 8000
CMD ["uvicorn","api.main:app","--host","0.0.0.0","--port","8000"]
