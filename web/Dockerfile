# Patchwork live demonstration (FYP-1 deployment).
# Build from the repository root:  docker compose -f web/docker-compose.yml up --build
FROM python:3.12-slim

# Docker command-line client: the test sandbox starts its own container through the
# host's Docker daemon (the socket is mounted by docker-compose.yml).
RUN apt-get update \
    && apt-get install -y --no-install-recommends docker-cli \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .

COPY web ./web
COPY benchmarks/corpora/requests ./benchmarks/corpora/requests
COPY benchmarks/e1 ./benchmarks/e1
COPY benchmarks/results/final1_report_numbers.json ./benchmarks/results/final1_report_numbers.json
COPY benchmarks/results/trajs_lit4arm_n28 ./benchmarks/results/trajs_lit4arm_n28
COPY benchmarks/results/trajs_lit4arm_n28_seed43 ./benchmarks/results/trajs_lit4arm_n28_seed43
COPY benchmarks/results/trajs_lit4arm_n28_seed44 ./benchmarks/results/trajs_lit4arm_n28_seed44

ENV PATCHWORK_WEB_HOST=0.0.0.0 \
    PATCHWORK_WEB_PORT=8765 \
    PATCHWORK_WORK_DIR=/tmp/patchwork-work
EXPOSE 8765
CMD ["python", "-m", "web.server"]
