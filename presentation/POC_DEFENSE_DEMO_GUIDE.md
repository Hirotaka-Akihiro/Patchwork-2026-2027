# Patchwork POC Live Demonstration Guide (5–8 Minutes)
## Defense Room Operational Playbook for Faculty Committee

- **Target Duration**: 5–8 minutes (hard ceiling: 10 minutes)
- **Primary Presenter**: M. Abdullah Aamir (or joint with M. Abdullah Ali)
- **URL**: `http://127.0.0.1:8000` (served by `python app.py`)
- **Offline Fallback**: `patchwork-poc/web/snapshot.html` (file:// protocol, zero Python required)

---

### 1. Structure of the Defense Session

| Phase | Component | Duration | Lead Speaker | Focus |
| :---: | :--- | :---: | :--- | :--- |
| **Part 1** | Slide Presentation (Slides 01–10) | **5–7 min** *(max 10m)* | Ali (01–05) & Aamir (06–10) | Problem, Gap, M1–M5, 2³ Factorial Design |
| **Part 2** | Live POC Demonstration | **5–8 min** *(max 10m)* | Aamir / Ali | Live M1–M2 pipeline on requests, M3/M4 simulations |
| **Part 3** | Committee Examination & Q&A | **10–15 min** | All 3 Members (Ali, Aamir, Kiani) | Dr. Adil Majeed, Dr. Usman Habib, Panel probes |

---

### 2. Pre-Defense Preparation Checklist (Run 10 mins before defense)

```bash
# 1. Open Terminal in patchwork-poc/
cd patchwork-poc

# 2. Run offline self-test to verify graph and pure-Python PageRank
python app.py --selftest
# Output MUST show: selftest: PASS (3 issues)

# 3. Verify compile gate
python compile_gate.py
# Output MUST show: 10/10 malformed_rejected

# 4. Launch the local web server
python app.py
# Output MUST show: URL: http://127.0.0.1:8000
```
- Open your browser to `http://127.0.0.1:8000`.
- Have a second tab open with `web/snapshot.html` as an instant offline fallback if the local port is interrupted.

---

### 3. Step-by-Step 5–8 Minute Live Demonstration Script

#### Step 1: The Orientation & Architecture Setup (1:00 min)
*Speaker: M. Abdullah Aamir*
- **Action**: Display `http://127.0.0.1:8000` on the projector.
- **Spoken Script**:
  > *"Respected committee members, to prove that our structural approach is not theoretical, we built a fully functional, offline-first proof-of-concept on Python’s `requests` codebase (v2.34.2). The entire backend runs in pure Python using standard libraries with zero external dependencies.*  
  > *In the top right, you can see our Tree-sitter graph: **787 functions and classes with 864 call and inheritance edges**, extracted in under a tenth of a second.*  
  > *We test this across three authentic bug reports from the requests repository."*

#### Step 2: The Core Live Pipeline Run on Issue #6628 (2:30 min)
*Speaker: M. Abdullah Aamir*
- **Action**: Ensure `#6628 JSON pickling` is selected, then click the blue **"Run pipeline"** button.
- **Spoken Script as Stages Complete**:
  > 1. *"**Stage 1: The Naive Grep Noise Floor**: When an agent searches for keywords across the codebase, flat grep returns 25 matching files. Only 1 is relevant—a precision of 4%, flooding the model with 96% noise.*  
  > 2. *"**Stage 2: Structural AST Graph**: Instead of raw text files, our Tree-sitter parser builds the complete AST dependency graph of all 787 symbols.*  
  > 3. *"**Stage 3: Personalized PageRank Convergence**: In just **9 milliseconds** across 25 iterations, our power-iteration algorithm walks the graph edges and ranks the symbols. Look at the result: **the true ground-truth fix—`JSONDecodeError.__reduce__`—is ranked #1 with the highest authority score of 0.205.** We took a needle in a 50,000-line haystack and handed it directly to the model as node #1.*  
  > 4. *"**Stage 4: Agent Triage**: Fed with this exact 32-token AST slice rather than 1,400 lines of grep noise, the LLM diagnoses the exact bug in under two seconds: identifying the missing `__reduce__` method and sketching the exact fix."*

#### Step 3: Multi-Issue Generalization & Robustness (1:30 min)
*Speaker: M. Abdullah Ali*
- **Action**: Click `#3772 digest 401 guard`, click **"Run pipeline"**. Then click `#1084 redirect header purge`, click **"Run pipeline"**.
- **Spoken Script**:
  > *"This is not a cherry-picked trick. If we switch to Issue #3772 (a digest authentication flaw), Personalized PageRank converges in 4 milliseconds, ranking the ground truth in the top 8.*  
  > *If we switch to Issue #1084 (a redirect header leak), PageRank converges in 4 milliseconds, ranking the true bug at #4.*  
  > *Across all evaluated issues, the true fix is consistently elevated into the top ranks, cutting retrieval noise from thousands of irrelevant tokens down to a concise, actionable subgraph."*

#### Step 4: The Roadmap Preview — M3 Scalpel & M4 Mechanic (1:30 min)
*Speaker: M. Abdullah Aamir*
- **Action**: Scroll down to the **"Roadmap Preview · not yet implemented"** section.
- **Spoken Script**:
  > *"M1 and M2 are live and running right now. As declared in our proposal, M3 and M4 are our Mid-1 and Mid-2 milestones. We have implemented their simulation models directly in this dashboard:*  
  > - *(Click 'Simulate structural edit')*: *"**M3 Structural Editing (The Scalpel)**: When the agent proposes an edit, LibCST validates the syntax before writing to disk. As proven in our benchmark, our pre-disk compile gate rejects **10 out of 10 syntactically broken patches** in 1.5 milliseconds—preventing the agent from corrupting repository state.*  
  > - *(Click 'Simulate repair loop')*: *"**M4 Structural Repair (The Mechanic)**: In Tier Two, when tests fail in the Docker sandbox, the pytest traceback is parsed, mapped back to the failing AST node, and re-injected for bounded repair attempts, resolving the defect in three iterations."*

#### Step 5: Wrap-up & Transition to Q&A (0:30 min)
*Speaker: M. Abdullah Ali*
- **Action**: Point to the footer bar.
- **Spoken Script**:
  > *"Every metric shown here—0.096s AST build, sub-10ms PageRank, 10/10 compile rejections—is fully reproducible by running `python benchmark.py`. This working POC verifies that our foundational pipeline is operational, deterministic, and ready for our 320-rollout SWE-bench Pro factorial sweep.*  
  > *Thank you, respected committee members. We are now open for your questions."*

---

### 4. Handling Committee Interjections During the Demo

- **If Dr. Adil asks**: *"Is this PageRank running NetworkX?"*
  - **Answer**: *"No, Dr. Adil. It is a pure-Python power-iteration implementation running standard library only. It converges in 9 milliseconds and mathematically matches NetworkX results with zero dependencies."*
- **If Dr. Usman Habib asks**: *"Why does it show Docker sandbox unavailable in the footer?"*
  - **Answer**: *"Dr. Usman, our Docker sandbox harness is implemented in `bench_docker.py` and requires the local Docker daemon running on our workstation. For this portable laptop demo, we run offline-first so network or container daemon states never jeopardize the defense presentation."*
- **If Ms. Bushra Tariq asks**: *"Can a developer actually use this today?"*
  - **Answer**: *"Yes. Running `python app.py` launches this local server, and our planned Final deliverable packages this entire M1–M5 pipeline as an installable CLI and MCP server for VS Code and Cursor."*
