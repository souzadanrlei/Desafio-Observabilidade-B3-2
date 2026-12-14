FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

USER 10001:10001
EXPOSE 8080

CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "4", "--timeout", "30", "app.main:app"]

FROM python:3.12-slim AS test

WORKDIR /srv

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt pytest

COPY app ./app
COPY tests ./tests

CMD ["python", "-m", "pytest", "-q"]
