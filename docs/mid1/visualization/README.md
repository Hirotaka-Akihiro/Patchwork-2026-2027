# Patchwork M1/M2 Interactive Visualizer

This directory hosts the self-contained, interactive HTML5 Canvas visualizer demonstrating the Mid-1 R&D deliverables:
- **M1 Code Property Graph (CPG)**: Modules, classes, functions, and typed edges (`calls`, `contains`, `defines`, `imports`) with static call resolution telemetry (`resolved`, `ambiguous`, `external`).
- **M2 Retrieval & Diffusion Pipeline**: Lexical BM25F seed selection, Topic-Sensitive PageRank diffusion, Reciprocal Rank Fusion ($k=60$) ranking ladder, and token-bounded prompt context assembly ($\le 3,500$ tokens).

## Opening the Visualizer
Simply open `index.html` in any modern web browser (Edge, Chrome, Firefox, Safari).  
It is completely self-contained with zero external CDN or npm dependencies and functions entirely offline:

```powershell
start docs/mid1/visualization/index.html
```

## Regenerating or Running on Other Targets
You can export this visualizer for any target Python codebase or precomputed graph JSON using the `patchwork visualize` CLI command:

```powershell
# Visualize requests corpus with E1 benchmark issue 2408
uv run patchwork visualize benchmarks/corpora/requests/src/requests --issue benchmarks/e1/issue-2408.txt --out docs/mid1/visualization/index.html

# Visualize any arbitrary Python directory
uv run patchwork visualize path/to/repo --out my_repo.html
```
