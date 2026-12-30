FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app/backend

COPY backend/requirements.txt .

RUN python -m pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/alembic.ini ./alembic.ini

COPY data /app/data

RUN groupadd --system --gid 10001 appuser \
    && useradd --system --uid 10001 --gid 10001 appuser

USER 10001:10001

EXPOSE 8000

CMD ["sh", "-c", "python -m alembic upgrade head && python -m app.seed_database && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
