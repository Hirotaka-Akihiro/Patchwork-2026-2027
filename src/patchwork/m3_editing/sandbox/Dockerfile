FROM python:3.12-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends git patch \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/patchwork
COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir . pytest \
    && patchwork --help > /dev/null

ENV TMPDIR=/tmp
WORKDIR /workspace
