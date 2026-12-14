# Stage 1: Install lean runtime dependencies only
FROM python:3.13-slim-trixie AS builder

WORKDIR /build
COPY requirements-prod.txt .
RUN pip install --no-cache-dir --target=/deps -r requirements-prod.txt && \
    find /deps -type d -name "__pycache__" -exec rm -rf {} + && \
    find /deps -type f -name "*.pyc" -delete

# Stage 2: Minimal Distroless runtime (no shell, no apt/pip, non-root UID 65532)
FROM gcr.io/distroless/python3-debian13:nonroot

ARG APP_VERSION=dev-local
ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/deps:/app

WORKDIR /app
COPY --from=builder --chown=65532:65532 /deps /deps
COPY --chown=65532:65532 app ./app

USER 65532:65532
EXPOSE 8000

# Distroless python3 ENTRYPOINT is already /usr/bin/python3
CMD ["-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
