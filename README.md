<h1 align="center">HybridEvo</h1>
<p align="center"><strong>Evolving agent harnesses through code and knowledge</strong></p>
<p align="center">
  <a href="README_zh.md">中文</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#key-results">Key results</a> ·
  <a href="#quick-start">Quick start</a>
</p>

**Improve the agent around the model, while keeping the model's weights fixed.** HybridEvo evolves the *harness*: the code and knowledge that support an LLM as it interacts with an environment.

Unconstrained code evolution can turn task-specific shortcuts into brittle programs. Our idea is to separate **how the agent works** from **what it knows**, and preserve the executor's role in task decisions.

## How it works

<p align="center">
  <img src="docs/assets/overview.svg" width="1100" alt="HybridEvo architecture: mechanism code and natural-language knowledge support a frozen executor through a trusted host. An optimizer uses search traces to propose and select improvements to both layers.">
</p>

- **Mechanisms** handle exploration, context, state and loop avoidance. Their goal inputs are masked by the host.
- **Knowledge** stores reusable principles and task experience in natural language, which the host injects into executor requests.
- **The executor** receives the real goal and proposes actions. Its weights stay fixed; the host checks action provenance, and candidate code runs in a sandbox.

An optimizer reads search trajectories, proposes improvement and exploration candidates, and evaluates them before updating the harness. Periodic consolidation turns specific experience into reusable principles. The optimizer can use a single LLM call or a coding agent, optionally guided by an experience playbook.

The repository includes adapters for **ALFWorld** and **ScienceWorld**.

## Key results

ALFWorld success rates (%), with **Qwen3-8B** as executor and **DeepSeek-V4.1-Flash** as optimizer:

| Method | Seeds | L1 | L2 | L3 | Collapse rate ↓ |
|---|---:|---:|---:|---:|---:|
| Initial harness | – | 53.3 | 47.4 | 43.3 | – |
| Meta-Harness-style evolution | 9 | 91.8 | 20.1 | 11.1 | 89% |
| **HybridEvo** | 20 | **76.7** | **57.4** | **43.6** | **10%** |

L1: new games of familiar task types. L2: human-written goals. L3: unseen task types. HybridEvo aggregates 20 seeds across three optimizer settings. Collapse means L3 < 30%, or L2 falling more than 10 percentage points below the initial harness.

HybridEvo improves performance on new games and human-written goals while retaining the initial harness's average performance on unseen task types.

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

This runs one evolution round with a **fake LLM** and fixture tasks; no GPU or model endpoint is needed. The sandbox requires `unshare`, `ldd`, `libseccomp.so.2` and enabled unprivileged user namespaces. Output goes to `runs/fake/`. This checks the software flow, not model performance.

For model-backed runs, configure model endpoints and local environment paths using the examples in `configs/`.

## License and acknowledgements

HybridEvo's own source is [MIT licensed](LICENSE). We build on ALFWorld and ScienceWorld, with inspiration from Meta-Harness, HDA, GEPA, ACE and SkillOpt. Third-party environment code, datasets and model weights are not bundled.
