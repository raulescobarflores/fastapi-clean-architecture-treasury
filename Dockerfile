FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
COPY migrations ./migrations

RUN pip install --upgrade pip && pip install .

EXPOSE 8000

CMD ["sh", "-c", "python -m treasury_sync.infrastructure.db.migrator up && uvicorn treasury_sync.main:app --host 0.0.0.0 --port 8000"]
