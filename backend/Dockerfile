# Yuno backend — production image for ECS Fargate.
#
# Runs uvicorn on 0.0.0.0:8000 behind the ALB. Default runtime is the key-free
# DemoRuntime, so the container needs only Python. To run the real OpenClaw
# runtime (YUNO_RUNTIME=openclaw), build with --build-arg WITH_OPENCLAW=1 to add
# Node + the openclaw CLI (see the comment below).
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    YUNO_HOST=0.0.0.0 \
    YUNO_PORT=8000 \
    # SQLite lives on the mounted EFS volume (see Terraform), so it survives
    # task restarts. Override with YUNO_DATABASE_URL to use Postgres instead.
    YUNO_DB=/data/yuno.db

WORKDIR /app

# A pip cache mount keeps third-party wheels across builds, so editing source
# doesn't re-download FastAPI/SQLAlchemy/etc. — the install layer re-runs but
# pulls from cache. The dependency list stays single-sourced in pyproject.toml
# (no duplicated requirements here to drift).
COPY pyproject.toml README.md ./
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && pip install ".[server]"

# Optional: bake in the real OpenClaw runtime (Node CLI). Off by default to keep
# the image small; the DemoRuntime needs none of this.
ARG WITH_OPENCLAW=0
RUN if [ "$WITH_OPENCLAW" = "1" ]; then \
      apt-get update && apt-get install -y --no-install-recommends curl ca-certificates gnupg && \
      curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
      apt-get install -y --no-install-recommends nodejs && \
      npm install -g openclaw && \
      apt-get clean && rm -rf /var/lib/apt/lists/* ; \
    fi

# The data dir is the EFS mount point; create it so a no-volume run still works.
RUN mkdir -p /data
EXPOSE 8000

# Container-level healthcheck; the ALB target group probes the same /api/health.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/health').status==200 else 1)"

CMD ["python", "-m", "yuno.api"]
