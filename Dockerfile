FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    STABLE_HOST=0.0.0.0 \
    STABLE_PORT=8765 \
    STABLE_DB_PATH=/app/data/stable.sqlite3

WORKDIR /app
COPY stable ./stable
COPY main.py ./main.py

RUN useradd --create-home --uid 10001 stable \
    && mkdir -p /app/data \
    && chown -R stable:stable /app/data
USER stable

EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/api/health', timeout=2).read()" || exit 1

CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8765"]
