FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SITE_ROOT=/app/site

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --no-create-home app

RUN apt-get update \
    && apt-get install --no-install-recommends --yes age \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=app:app backend/app ./app
COPY --chown=app:app backend/alembic ./alembic
COPY --chown=app:app backend/alembic.ini ./alembic.ini
COPY --chown=app:app backend/scripts ./scripts
COPY --chown=app:app index.html community.html code-runner.html events.html join.html programs.html projects.html results.html team.html terminal.html /app/site/
COPY --chown=app:app code-runner.js styles.css script.js ghost-terminal.js /app/site/
COPY --chown=app:app admin /app/site/admin
COPY --chown=app:app assets /app/site/assets
RUN mkdir -p /app/media && chown app:app /app/media

USER app:app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)" || exit 1

CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]