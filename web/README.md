# Patchwork live demonstration

A local web front end that runs the Patchwork modules live on a sample repository:

1. **Build the code graph** (M1)
2. **Find the code for an issue** (M2 ranking, plus the agent's `search_entity` and `traverse_graph` tools)
3. **Edit with safety checks** (M3 `readCode` / `editCode`; broken edits are rejected and the file is left unchanged)
4. **Run the tests in isolation** (M3 Docker sandbox, networking disabled)

Two further pages replay **recorded** agent runs and show the **recorded** experiment results from
`benchmarks/results/`; both are labelled as recorded in the interface.

The demo shop (`web/samples/shop`) contains a real bug: `apply_discount` multiplies by the discount
rate instead of subtracting it, so 3 of its 4 tests fail until the fix is applied in step 3.

## Run in Docker (deployment target)

Requires Docker Desktop (or Docker Engine) running.

```powershell
docker build -t patchwork-sandbox:final1 -f src/patchwork/m3_editing/sandbox/Dockerfile .
docker compose -f web/docker-compose.yml up --build
```

Open <http://localhost:8765>. The first command builds the image the test sandbox uses; the
compose file mounts the Docker socket so the sandbox can start its own container.

## Run without Docker

```powershell
uv sync --all-extras
uv run python -m web.server
```

Open <http://127.0.0.1:8765>. Steps 1-3 and the recorded pages work without Docker; step 4 reports
that Docker is not running.

## Tests

```powershell
uv run pytest tests/test_web_server.py
```
