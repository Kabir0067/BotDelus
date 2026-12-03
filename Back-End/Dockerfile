FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN SECRET_KEY=build-only ENVIRONMENT=build DEBUG=false python manage.py collectstatic --noinput \
    && useradd --create-home --uid 1000 botdelus \
    && mkdir -p /app/media /app/data \
    && chown -R botdelus:botdelus /app

USER botdelus
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://localhost:8000/health/ || exit 1

# gthread workers keep long AI calls and SSE streams from blocking other requests.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--worker-class", "gthread", \
     "--workers", "3", "--threads", "8", "--timeout", "180", "--graceful-timeout", "30", \
     "--access-logfile", "-", "--forwarded-allow-ips", "*"]
