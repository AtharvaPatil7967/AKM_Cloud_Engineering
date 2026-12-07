FROM docker.io/library/python:3.12.16-slim-bookworm@sha256:1475c4f5b6bcb7d35e57661d6f5d7429ec4041275633c15f2b49350ac898276d

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

COPY requirements.txt ./
RUN python -m pip install --no-cache-dir --only-binary=:all: --index-url https://pypi.org/simple -r requirements.txt \
    && python -m pip check \
    && groupadd --gid 10001 calculator \
    && useradd --uid 10001 --gid 10001 --no-create-home --no-log-init calculator

COPY app/ ./app/

USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
