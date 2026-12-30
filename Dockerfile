FROM python:3.12-slim-bookworm

LABEL org.opencontainers.image.source="https://github.com/gkozyrev/koordinator"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client-15 && rm -rf /var/lib/apt/lists/*
COPY requirements.lock .
RUN python -m pip install --no-cache-dir --require-hashes --only-binary=:all: -r requirements.lock && python -m pip check

COPY local.py server.py ./
COPY koordinator/ ./koordinator/
RUN mkdir /storage && chown 1000:1000 /storage
USER 1000:1000
CMD ["python", "local.py", "serve"]
