# API image. Build from the repo root: docker build -f infra/api.Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/app/services/api:/app/packages/engine \
    SEED_DIR=/app/data/seed

WORKDIR /app
COPY services/api/requirements.txt services/api/requirements.txt
RUN pip install -r services/api/requirements.txt

COPY packages/engine/too_early_engine packages/engine/too_early_engine
COPY services/api/app services/api/app
# Migrations ship in the image so `docker compose` can apply them (the `migrate` service).
COPY packages/engine/alembic.ini packages/engine/alembic.ini
COPY packages/engine/migrations packages/engine/migrations
# The sourced seed corpus ships in the image; without it the engine falls back to a 5-row demo set.
COPY data/seed data/seed

RUN useradd --uid 10001 --no-create-home app
USER app

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
