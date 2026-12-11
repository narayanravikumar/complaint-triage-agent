FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OTEL_INSTRUMENTATION_A2A_SDK_ENABLED=false

COPY pyproject.toml README.md ./
COPY src ./src
COPY data ./data
COPY evals ./evals
RUN pip install --no-cache-dir .

ENV PORT=8080
# Default: the triage API. The specialist uses the same image with a different command.
CMD ["sh", "-c", "uvicorn triage.api:app --host 0.0.0.0 --port ${PORT}"]
