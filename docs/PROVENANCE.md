# Source provenance

HybridEvo reorganizes the project's own research implementation into a standalone package. The following relative source names and hashes identify the implementations used; the original workspace is not included. Model prompts, algorithmic thresholds and frozen candidate code retain their original bytes.

| Public module | Original source | Source SHA256 | Adaptation |
|---|---|---|---|
| `hybridevo/harness/resolver.py` | `src/rsi_loop/two_layer/v2/resolver.py` | `602fb7abe6225480363b59b92678fd9fbacbc9e5f6ac7493b47ea5952eafa256` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/worker.py` | `src/rsi_loop/worker.py` | `cb5949ded46b76203bc10eb9066e7ba05514bf309ef98b60b2e41a7c8644d8bd` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/bootstrap.py` | `src/rsi_loop/bootstrap.py` | `ae3d0685ff66be86a9d138c84a5f100a0e8cc65c62ed02dfd052916986b02d0d` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/tool_bootstrap.py` | `src/rsi_loop/coding_agent/bootstrap.py` | `399c78017387219656cb80118e64995c1ccf9c45438edc5a368a11d071b26722` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/tool_worker.py` | `src/rsi_loop/coding_agent/tool_worker.py` | `013b8e331fccb65a5bcdacc8e0afe6f161badfef4c2fffe1c7a7e1698cba486e` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/runner.py` | `src/rsi_loop/sandbox.py` | `408f4fca3ea956ecf18bb5603c25c7792f2d0083638562fdb05ccfcf60768733` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/proposers/prompts/` | `src/rsi_loop/propose.py` | `c511a4af89e0ddc2db24423657e9d7d1067395744916bc57c9cf92e123dfa161` | Exact evaluated prompt constants, UTF-8 bytes preserved. |
| `hybridevo/proposers/prompts/` | `src/rsi_loop/two_layer/v2/proposal.py` | `a067053118cc5fba665493d7852c2e4d4dd73d8d397c35bed8caabdc1e644fb1` | Exact evaluated prompt constants, UTF-8 bytes preserved. |
| `hybridevo/proposers/prompts/` | `src/rsi_loop/repr_data/proposal.py` | `ec60540a272806a6d85f46be498badb91b73684bfcfcf963ccd0e8ac1c87d014` | Exact evaluated prompt constants, UTF-8 bytes preserved. |
| `hybridevo/proposers/prompts/` | `src/rsi_loop/coding_agent/compare/proposal.py` | `08ca8f9d381f6e811739fa2b6ec0434d4f6ec4891e099c4ccde4853b25121143` | Exact evaluated prompt constants, UTF-8 bytes preserved. |
| `hybridevo/proposers/prompts/` | `src/rsi_loop/proposer_playbook/handbook.py` | `180fa6dfcf5c386ffd9af91830883266cd6b3eaf50024917a637597201f17d83` | Exact evaluated prompt constants, UTF-8 bytes preserved. |
| `baselines/initial` | `src/rsi_loop/h0/agent.py` | `1cd692bccb612da8d6f862c9bf40a093f021161e5f04a8d1845a010222d07135` | Mechanical module/path adaptation; algorithm unchanged. |
| `baselines/unconstrained` | `src/rsi_loop/h0/agent.py` | `1cd692bccb612da8d6f862c9bf40a093f021161e5f04a8d1845a010222d07135` | Mechanical module/path adaptation; algorithm unchanged. |
| `baselines/decision-constrained` | `src/rsi_loop/h0/agent.py` | `1cd692bccb612da8d6f862c9bf40a093f021161e5f04a8d1845a010222d07135` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/evolve/policy.py` | `src/rsi_loop/two_layer/v2/policy.py` | `cf143f57fa6775cc56feb6bd16a0e729c99951d81a147eff65ec2047388076d6` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/evolve/policy.py` | `src/rsi_loop/repr_data/chain.py` | `6b8641d597115222d57d47dfaed718245f8a93541aada0b39983b80f7eae1bd9` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/proposers/traces.py` | `src/rsi_loop/propose.py` | `c511a4af89e0ddc2db24423657e9d7d1067395744916bc57c9cf92e123dfa161` | Unchanged failure/success selection and head/tail/invalid-step compression; fixture count injectable. |
| `hybridevo/eval/bootstrap.py` | `src/rsi_loop/big_eval/report.py` | `e2aff72b69af7d57865abe137f394d20518ce5be185b62d2c03c11547a220ffa` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/proposers/files.py` | `src/rsi_loop/coding_agent/common.py` | `340476908854aa198bd86937c798cfe878f04ff762b5b5fc768dd263dd33278e` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/harness/proxy.py` | `src/rsi_loop/proxy.py` | `5ebad8519bb5748ea9b1cf8c83737951c1f5931abcdcc5555e7c8cbaf639d4a4` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/harness/runtime.py` | `src/rsi_loop/repr_data/evaluation.py` | `b46adf958abfe5769c33f6974073f8923061b7dd41806d6ae206a19b3d9854ca` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/envs/alfworld.py` | `src/m0_baseline/run.py` | `a18cc2a5154c2494503d2e99b369ca947394df4f5ec1fe035ea7f00f8289af65` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/envs/scienceworld.py` | `src/rsi_loop/sciworld/calib/adapter.py` | `0d36023e112ba06685f2054f7da971c5802337b5e50545ae9340be2cc0f85d6a` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/envs/scienceworld.py` | `src/rsi_loop/sciworld/mini/adapter.py` | `59fb2010e3e5dbd30f4e83d011298e7ce37cee67e7a77bac078d818171de7fa6` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/gate.py` | `src/rsi_loop/test_stage_a.py` | `4154fb1a4f9a34adf19bc7b8b6dd9ea5c366fc8246da91696e9148181fc76f06` | Controlled original probes; host paths replaced with freshly created public canary. No live model. |
| `hybridevo/sandbox/tools.py` | `src/rsi_loop/coding_agent/sandbox.py` | `cc1722e5723591956f67421ef28818ac414a62e426d9f92c41d218cc9eae8ca7` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/tools.py` | `src/rsi_loop/coding_agent/compare/sandbox.py` | `8b324d14326f017992d6280b1dec3b925c832d722d9ab3b810c58a6587a4f143` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/sandbox/tool_gate.py` | `src/rsi_loop/coding_agent/security_tests.py` | `8092abeb4d9208fb2b934f31afe70250d806145a615724cc24c4bfebcacd63be` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/proposers/coding.py` | `src/rsi_loop/coding_agent/compare/proposal.py` | `08ca8f9d381f6e811739fa2b6ec0434d4f6ec4891e099c4ccde4853b25121143` | Frozen source verified against protocol hash. Group identifiers and endpoint configuration renamed; prompt bytes and control flow retained. |
| `hybridevo/proposers/playbook.py` | `src/rsi_loop/proposer_playbook/handbook.py` | `180fa6dfcf5c386ffd9af91830883266cd6b3eaf50024917a637597201f17d83` | Six allowlisted input chain roots; synthesis and compression unchanged. Configurable output and endpoint. |
| `hybridevo/proposers/single.py` | `src/rsi_loop/repr_data/proposal.py` | `ec60540a272806a6d85f46be498badb91b73684bfcfcf963ccd0e8ac1c87d014` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/proposers/single_flat.py` | `src/rsi_loop/two_layer/v2/proposal.py` | `a067053118cc5fba665493d7852c2e4d4dd73d8d397c35bed8caabdc1e644fb1` | Flat comparison conditions only; obsolete patch representation not included in evolution entry. |
| `hybridevo/proposers/remote.py` | `src/rsi_loop/coding_agent/compare/remote.py` | `9f42c9bbbec5bcacfe19ab99d38a8b3701cdb1cac0063657e5e809458de66e44` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/evolve/chain.py` | `src/rsi_loop/two_layer/v2/chain.py` | `0d3a5e962687b60d035143e4e36fcf599fe3c70bc1ed5dcf4574b8d33253e819` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/evolve/chain.py` | `src/rsi_loop/repr_data/chain.py` | `6b8641d597115222d57d47dfaed718245f8a93541aada0b39983b80f7eae1bd9` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/envs/scienceworld_proxy.py` | `src/rsi_loop/sciworld/mini/base_proxy.py` | `2d476e56ad2a3c67128b87d3349983164438d90321b9c1f117e955d34766d6da` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/envs/scienceworld_proxy.py` | `src/rsi_loop/sciworld/mini/proxy.py` | `01881164bb05a42037d8b5b17a3cf4c0557027fc638cee4aab649bd8a5b8b6eb` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/eval/scienceworld.py` | `src/rsi_loop/sciworld/mini/evolution_eval.py` | `b18a2a24a36acbb1c1557905ece7e8620ad8848dedea5cecc5e4ff37d973ffa7` | Same template/provenance checks and score semantics; standalone configurable evaluation orchestration. |
| `hybridevo/eval/bootstrap.py` | `src/rsi_loop/proposer_playbook/analysis.py` | `1b701e8398edddd5362a0559fd19fa89c535e77998f0999a553a54b1edc6fd40` | Mechanical module/path adaptation; algorithm unchanged. |
| `hybridevo/harness/package.py` | `src/rsi_loop/repr_data/common.py` | `8d9b792b06e1e1b46da1e3ccec1533f0e67a99e4e22737a0ca6e8e3d540951e9` | Standalone configuration and orchestration; original algorithmic checks retained. |
| `hybridevo/eval/engine.py` | `src/rsi_loop/two_layer/v2/evaluation.py` | `34856fb0c8890d0218840c3cbf4b8a75592348b1c870e57b4fc8da7971e5890b` | Standalone configuration and orchestration; original algorithmic checks retained. |
| `hybridevo/models.py` | `src/rsi_loop/proxy.py` | `5ebad8519bb5748ea9b1cf8c83737951c1f5931abcdcc5555e7c8cbaf639d4a4` | Standalone configuration and orchestration; original algorithmic checks retained. |
| `hybridevo/eval/metrics.py` | `src/rsi_loop/l2_clean/aggregate.py` | `485e3acec7d5ac8050622a34651bcf4b454a9cc829c3d2f7c6415f3ea32f504e` | Standalone configuration and orchestration; original algorithmic checks retained. |
| `scripts/data.py` | `src/rsi_loop/big_eval/setup.py` | `63815eb225384c11bc91a54db3460948317be4d46ffaf230eaa209f4100c9f6b` | Standalone configuration and orchestration; original algorithmic checks retained. |

The seven optimizer prompts are checked against `prompt-hashes.json`. Historical names inside frozen prompt text are retained for behavioral reproducibility; they are not public configuration names. Each example in `harnesses/` has a `meta.json` containing its condition, seed and source hashes, without evaluation scores.

The optimizer playbook is frozen at SHA256 `007590b0de7aff6da6f36968d03de969de5b1359614ba9b833758e61731460e4`.

No HDA implementation, simulator source, benchmark annotations, model weights or private experiment logs are included. Dataset identifiers and the official download/rebuild script are described in [THIRD_PARTY.md](../THIRD_PARTY.md).
