<h1 align="center">HybridEvo</h1>
<p align="center"><strong>Evolving agent harnesses through separated mechanism code and natural-language knowledge</strong></p>
<p align="center">
  <a href="README_zh.md">中文</a> ·
  <a href="#why-hybridevo">Why HybridEvo</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#key-results">Key results</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#code-map">Code map</a>
</p>

**HybridEvo improves the agent system around an LLM while keeping the execution model's weights fixed.** Instead of fine-tuning the model, it evolves the *harness*—the code and knowledge that mediate between the model and its environment.

<a id="why-hybridevo"></a>
## Why HybridEvo

Unconstrained code evolution can reach high scores on familiar tasks by hard-coding task-specific parsers, heuristics, and shortcuts directly into Python logic. When task descriptions are rephrased by humans or task types change, those brittle shortcuts often collapse.

HybridEvo constrains the representation and runtime boundaries rather than relying on ad-hoc prompts alone:

- **Separate *how the agent works* from *what it knows***: domain-general interaction logic lives in sandboxed mechanism code (`core.py`), while reusable lessons and task experience live in natural language (`principles.md`, `knowledge.json`).
- **Keep the frozen executor in charge of task decisions**: a trusted host isolates raw goal inputs from mechanism code, injects the real goal and accumulated knowledge into executor requests, and checks action provenance before stepping the environment.

<a id="architecture"></a>
## Architecture

<p align="center">
  <img src="docs/assets/overview.svg" width="1100" alt="HybridEvo architecture: in the execution loop, a trusted host masks raw goal inputs to sandboxed mechanism code, restores the real goal and injects natural-language knowledge into requests to a frozen executor, and checks action provenance before stepping the environment. In the evolution loop, search traces feed a separate optimizer that proposes improve and explore candidates, evaluates them on search tasks, and periodically consolidates experience into reusable principles.">
</p>

### Core components

| Component | Role | Implementation |
|---|---|---|
| **Mechanism code** | *How the agent works*: exploration, state tracking, context management, and loop avoidance. Receives `{GOAL}` instead of raw goal text and runs inside an OS sandbox. | `core.py` |
| **Natural-language knowledge** | *What the agent knows*: reusable principles (≤600 Qwen3 tokens) and search-sourced task experience (≤30 entries, ≤2,000 serialized tokens), injected in full into executor requests. | `principles.md`, `knowledge.json` |
| **Trusted host** | Enforces boundaries on every step: masks goal inputs to code, restores the real goal and injects knowledge on an outbound message copy, enforces call/token budgets (`temp=0`), and verifies action provenance. | [`runtime.py`](hybridevo/harness/runtime.py), [`proxy.py`](hybridevo/harness/proxy.py), [`resolver.py`](hybridevo/harness/resolver.py) |
| **Frozen executor** | Receives the real goal, observation, and injected knowledge; reasons and proposes environment actions. Weights are never updated. | [`models.py`](hybridevo/models.py) |
| **Optimizer** | Separate role from the executor. Reads compressed search trajectories (all failures + representative successes) and proposes `improve` and `explore` candidates from the same parent via a single LLM call or a tool-sandboxed coding agent. Optionally uses a separate optimizer experience playbook (off by default; distinct from executor knowledge). | [`single.py`](hybridevo/proposers/single.py), [`coding.py`](hybridevo/proposers/coding.py), [`playbook.md`](hybridevo/proposers/playbook.md) |

> **Boundary semantics:** Goal masking is *input isolation*—in ALFWorld, model replies are returned unchanged to sandboxed code, so masking does not prove that no model reply can leak goal text. Likewise, the ALFWorld action gate checks *output provenance* (the returned action must appear in the latest current-step model reply or match the deterministic resolver over original legal actions, with at least one model call per step), not semantic independence. ScienceWorld additionally keeps executor thought text on the host and validates against official action templates and visible referents. See [`docs/PROTOCOL.md`](docs/PROTOCOL.md) for full details.

### Evolution & engineering design

- **Noise-aware search selection:** Each round generates two candidates (`improve` and `explore`) from the same parent and ranks valid candidates on search tasks (ties broken by smaller deterministic gzip size). Gains of ≥3 successes accept directly; gains of 1–2 rerun only the candidate and require a two-run mean at least 1 above the cached parent mean. Any provenance violation rejects the candidate; monitoring tasks never participate in selection.
- **Periodic consolidation (every 5 rounds):** Distills accumulated task experience into reusable principles and compact mechanisms. Consolidation runs 5 smoke tasks (up to 2 repair retries) and uses its own acceptance rule: at most 2 fewer search successes, paired with either fewer natural-language tokens or new normalized AST control/call structure without increasing language tokens.
- **OS-level sandboxing & frozen gates:** Candidate code and coding-agent tools execute inside Linux namespaces (`unshare --user --mount --net --pid`, minimal read-only root, `libseccomp`, dropped capabilities, `no_new_privs`), gated by pre-flight probes (`gate` / `tool-gate`). Optimizer prompts and example harnesses are hash-verified.

<a id="key-results"></a>
## Key results

ALFWorld success rates (%) with **Qwen3-8B** as frozen executor and **DeepSeek-V4.1-Flash** as optimizer:

| Method | Seeds | L1 | L2 | L3 | Collapse rate ↓ |
|---|---:|---:|---:|---:|---:|
| Initial harness | – | 53.3 | 47.4 | 43.3 | – |
| Meta-Harness-style evolution | 9 | 91.8 | 20.1 | 11.1 | 89% |
| **HybridEvo** | 20 | 76.7 | 57.4 | 43.6 | 10% |

- **Splits:** `L1` = new games of familiar task types; `L2` = human-written goal descriptions (152 cleaned games from 240 raw records); `L3` = unseen task types.
- **Metrics & scope:** *Collapse* means `L3 < 30%`, or `L2` dropping more than 10 percentage points below the initial harness (`47.4%`). *HybridEvo* aggregates 20 seeds across three optimizer settings (not 20 repeats of one configuration). *Meta-Harness-style evolution* is this project's unconstrained-evolution baseline implementation rather than an official reproduction by the original authors.
- **Tradeoff:** Compared with unconstrained code evolution, HybridEvo scores lower on familiar-type `L1` here, while substantially improving `L2`, `L3`, and run-to-run stability; its average `L3` stays close to the initial harness.

<a id="quick-start"></a>
## Quick start

On **Linux with Python 3.10**, from the repository root:

```bash
umask 077
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m hybridevo gate --config configs/fake.example.yaml
python -m hybridevo evolve --config configs/fake.example.yaml
```

This runs the pre-flight OS sandbox gate and one evolution round with a **fake LLM** and two fixture tasks (no GPU or model endpoint required; outputs to `runs/fake/`). The sandbox requires `unshare`, `ldd`, `libseccomp.so.2`, and enabled unprivileged user namespaces.

To also verify the tool sandbox, offline tests, and standalone evaluation flow:

```bash
python -m hybridevo tool-gate --config configs/fake.example.yaml
python -m unittest discover -s tests -v
python -m hybridevo evaluate --config configs/fake.example.yaml
```

> **Note:** Fake-LLM runs verify the software pipeline and sandbox boundaries only; they do **not** reproduce model performance. To re-run independently or evaluate another harness, copy the config with a fresh `run_dir` and pass `--harness <path>`. For live model-backed runs, configure endpoints, tokenizer, and local environment data using `configs/` and `scripts/data.py`.

<a id="code-map"></a>
## Code map & reproduction scope

| Area | Key files |
|---|---|
| CLI, config & model transport | [`hybridevo/cli.py`](hybridevo/cli.py), [`hybridevo/config.py`](hybridevo/config.py), [`hybridevo/models.py`](hybridevo/models.py) |
| Hybrid runtime, goal isolation & provenance gate | [`hybridevo/harness/runtime.py`](hybridevo/harness/runtime.py), [`hybridevo/harness/proxy.py`](hybridevo/harness/proxy.py), [`hybridevo/harness/resolver.py`](hybridevo/harness/resolver.py), [`hybridevo/harness/package.py`](hybridevo/harness/package.py) |
| Evolution loop & acceptance policy | [`hybridevo/evolve/chain.py`](hybridevo/evolve/chain.py), [`hybridevo/evolve/policy.py`](hybridevo/evolve/policy.py) |
| Optimizers, trace compression & optional playbook | [`hybridevo/proposers/single.py`](hybridevo/proposers/single.py), [`hybridevo/proposers/coding.py`](hybridevo/proposers/coding.py), [`hybridevo/proposers/traces.py`](hybridevo/proposers/traces.py), [`hybridevo/proposers/playbook.py`](hybridevo/proposers/playbook.py) |
| OS execution & coding-tool sandboxes | [`hybridevo/sandbox/runner.py`](hybridevo/sandbox/runner.py), [`hybridevo/sandbox/tools.py`](hybridevo/sandbox/tools.py), [`hybridevo/sandbox/gate.py`](hybridevo/sandbox/gate.py), [`hybridevo/sandbox/tool_gate.py`](hybridevo/sandbox/tool_gate.py) |
| Environments & stratified evaluation | [`hybridevo/envs/alfworld.py`](hybridevo/envs/alfworld.py), [`hybridevo/envs/scienceworld.py`](hybridevo/envs/scienceworld.py), [`hybridevo/eval/engine.py`](hybridevo/eval/engine.py), [`hybridevo/eval/scienceworld.py`](hybridevo/eval/scienceworld.py), [`hybridevo/eval/metrics.py`](hybridevo/eval/metrics.py) |
| Starting baselines, frozen examples & protocol | [`baselines/`](baselines/), [`harnesses/`](harnesses/), [`configs/`](configs/), [`docs/PROTOCOL.md`](docs/PROTOCOL.md), [`docs/PROVENANCE.md`](docs/PROVENANCE.md) |

**Reproduction scope:** This public repository provides the full runtime, sandbox, evolution, evaluation, and bootstrap code (`scripts/bootstrap_results.py`, for user-supplied CSVs), along with task-identifier manifests (`data/`) and five hash-verified frozen harness examples (`harnesses/`). It does **not** bundle third-party simulator source, benchmark annotations, model weights, or the complete per-seed historical archive needed to reconstruct the aggregate table above verbatim. For ScienceWorld, this release provides the environment adapter, stricter host proxy, and standalone evaluation entry point (`configs/scienceworld.example.yaml`).

## License & acknowledgements

HybridEvo's own source is [MIT licensed](LICENSE). We build on ALFWorld and ScienceWorld, with inspiration from Meta-Harness, HDA, GEPA, ACE, and SkillOpt. Third-party dependencies, upstream licenses, and data reconstruction instructions are documented in [THIRD_PARTY.md](THIRD_PARTY.md).
