FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY gallery/ gallery/
COPY docs/ docs/

CMD ["sh", "-c", "exec uvicorn gallery.public_search:create_app --factory --host 0.0.0.0 --port ${PORT:-8080} --no-access-log"]
