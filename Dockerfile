# Container image for the manifest reconcile job (a CronJob in dm-prod-ca-central-1).
# Base images come from the internal registry mirror; the build machine needs the VPN.
FROM registry.int.daymoor.dev/base/python:3.12-slim@sha256:9b4e2f7c1a6d08e3f5c2b9d4a7e1f0c3b8d6a2e5f9c4b1d7a3e8f2c6b0d5a9e4

ARG PIP_INDEX_URL=https://pypi.int.daymoor.dev/simple
ENV PIP_INDEX_URL=${PIP_INDEX_URL} PYTHONUNBUFFERED=1

LABEL org.opencontainers.image.source="https://github.com/day-moor/internal-tools" \
      org.opencontainers.image.title="reconcile" \
      org.opencontainers.image.vendor="Daymoor Freight"

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY scripts/ scripts/
COPY config/settings.example.toml config/settings.example.toml

USER 10001
# DM_OPS_TOKEN comes from the pod's Vault-synced secret at run time, never from the image.
ENTRYPOINT ["python", "scripts/reconcile/reconcile_manifest.py"]
