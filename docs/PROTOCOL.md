# Frozen protocol and portability boundaries

- ALFWorld: 50 search games, 36 monitoring games, 20 rounds, two proposals from the same parent per round. Select by first search success count, then smaller deterministic gzip size, then candidate index. A gain of at least 3 successes accepts directly; a gain of 1–2 reruns only the candidate and requires a two-run mean at least 1 above the cached parent mean. No validation score selects a candidate.
- Hybrid knowledge: at most 600 Qwen3 tokens of principles, 30 entries and 2,000 tokens of compact serialized knowledge (including identifiers and source references). Source references must be search episode identifiers. Fake mode uses a deterministic counting stub and cannot certify real tokenizer capacity.
- Integration: every fifth round, five search smoke episodes (2 placement, 2 cleaning, 1 heating), at most two repair retries. Acceptance allows at most two fewer successes and requires fewer language tokens, or new normalized AST control/call structure without more language tokens. This integration rule is intentionally different from the fast candidate gate.
- Single-call optimizer: temperature 0.9, seed fixed per chain, maximum 16,384 output tokens and 58,000 input tokens. Prompt overflow removes complete training examples from the tail. Examples retain all failures plus one success per represented type; key observations are the first three, last eight and first four invalid-action steps; initial observation is capped at 3,500 characters.
- Coding optimizer: 10 generations, 200,000 total input/output tokens, 58,000 input and 8,192 output per generation, 900-second proposal budget. Final two generations only test/submit. Mandatory tests run in the sealed tool sandbox; no generated code is executed on the host. Interrupted/uncertain remote requests are retained and not automatically replayed.
- All ordinary executor calls: temperature 0, thinking disabled, maximum 100 calls per episode, 32,000 input tokens per call and 1,024 output tokens. ALFWorld allows 50 steps. The ScienceWorld adapter retains 100 steps, 26 official action templates, exact legal-action validation and currently visible full object referents.
- The playbook is optional and off by default. Its checked-in UTF-8 text is frozen. Synthesis accepts exactly six explicitly listed chain roots, reads only round-owned raw records and does not discover report/evaluation directories. Chain-owned validation monitoring records are part of the original synthesis input; held-out evaluation scores are not.

## Runtime semantics

Goal isolation copies outbound model messages before host substitution and injects every knowledge entry. ALFWorld core observations receive the literal placeholder; model responses are returned unchanged, as in the frozen implementation. Thus this is input isolation, not a proof that no model response can reveal goal information. ScienceWorld also keeps the executor's thought text on the host, preserving its original stricter interface.

The ALFWorld decision gate accepts a literal action from the latest current-step reply or the original deterministic resolver output. The resolver's no-overlap fallback is the first original legal action; a current-step model call remains mandatory. This checks output provenance, not semantic independence. The historical unconstrained baseline bypasses only this decision gate; it still runs in the sandbox.

The independent package exposes raw core actions to the trusted host instead of adding and immediately parsing the historical empty wrapper envelope. Framework helper names referenced by frozen candidates remain compatible. Paths, credentials, transport and resource locations are configurable. Episode scheduling is configurable; monitoring is drained before run completion and never feeds selection. No GPU deployment or service supervision code is included.

## Release scope

The README contains the selected aggregate results. Per-seed scores, episode outcomes and private experiment records are not distributed. The five frozen harnesses are examples with content hashes, not a complete archive of the evaluated seeds. Fake-model tests check the implementation, not model performance.

The evaluation and bootstrap implementations remain available for new runs. `scripts/bootstrap_results.py` accepts explicit seed-summary and episode CSV paths; it does not bundle the original measurements.
