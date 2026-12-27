FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

COPY --chmod=0644 compatibility.py workspace.py server.py accounts.py store.py dashboard.py dashboard_views.py browser_actions.py schemas.py projects.py test_coordination.py ./
COPY --chmod=0755 assets/ ./assets/
USER 1000:1000
CMD ["python", "server.py"]
