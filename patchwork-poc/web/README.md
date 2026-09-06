# Patchwork POC-Lite — offline-first web front-end
Zero-build vanilla HTML/CSS/JS served by a Python-stdlib-only server (`app.py`).
No framework, no CDN, no node_modules, no external fonts.
**Launch (live):** `python app.py` (or `run.bat` / `run.sh`) → http://127.0.0.1:8000
**Launch (offline fallback):** `python app.py --snapshot` → `web/snapshot.html`
  (self-contained; opens via `file://` with zero Python).
**Offline behavior:**
- Server up, key + net → live PPR + live LLM diagnosis.
- Server up, no net → live PPR + committed cached LLM → heuristic.
- No server (file://) → precomputed PPR (inlined) + cached LLM → heuristic.
`--selftest` verifies the pure-Python PPR matches the networkx results in
`results.json` for all 3 issues. All numbers come from the committed artifacts.
