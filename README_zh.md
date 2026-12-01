<h1 align="center">HybridEvo</h1>
<p align="center"><strong>将机制代码与自然语言知识分离演化的 Agent Harness 框架</strong></p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="#why-hybridevo">问题与思路</a> ·
  <a href="#architecture">核心架构</a> ·
  <a href="#key-results">核心结果</a> ·
  <a href="#quick-start">快速开始</a> ·
  <a href="#code-map">代码导航</a>
</p>

**HybridEvo 保持执行模型权重不变，持续演化围绕模型工作的 Agent Harness。** 系统不训练或微调模型参数，而是改进连接模型与环境的程序逻辑和自然语言知识。

<a id="why-hybridevo"></a>
## 为什么需要 HybridEvo

让优化器自由改写 Agent 代码，很容易在熟悉题型上通过硬编码目标解析、任务专用分支和捷径获得高分；但一旦换用真人的自然语言描述或面对未见任务类型，这类脆弱程序往往会迅速失效。

HybridEvo 通过表示拆分与运行时边界来约束演化搜索，而不是只靠提示词提醒：

- **把“如何工作”与“知道什么”分开**：通用的交互机制放在沙箱化的机制代码（`core.py`）中，可复用的原则与任务经验以自然语言保存（`principles.md`、`knowledge.json`）。
- **保留冻结执行模型在任务决策中的作用**：由可信宿主隔离开给机制代码的原始目标输入，在发往执行模型的请求中恢复真实目标并注入知识，同时在执行动作前检查动作来源。

<a id="architecture"></a>
## 核心架构

<p align="center">
  <img src="docs/assets/overview.svg" width="1100" alt="HybridEvo 架构：执行过程中，可信宿主对机制代码遮蔽原始目标，在发往冻结执行模型的请求副本中恢复真实目标并注入自然语言知识，同时在环境执行前检查动作来源；演化过程中，搜索轨迹反馈给独立角色的优化器，由其生成 improve 与 explore 候选、在搜索集上评估筛选，并定期将经验整合为可复用原则。">
</p>

### 核心角色与表示

| 组件 | 职责 | 对应实现 |
|---|---|---|
| **机制代码** | **如何工作**：负责探索、状态跟踪、上下文管理与避免循环。在 OS 沙箱中运行，接收 `{GOAL}` 占位符而非原始目标文本。 | `core.py` |
| **自然语言知识** | **知道什么**：保存可复用原则（≤600 Qwen3 token）与来自搜索轨迹的任务经验（≤30 条、紧凑序列化后 ≤2,000 token），由宿主全量注入执行模型请求。 | `principles.md`、`knowledge.json` |
| **可信宿主** | 管理每一步的边界：对机制代码遮蔽目标输入，在发往模型的消息副本中恢复真实目标并注入知识，强制调用与 token 预算（`temp=0`），并校验动作来源。 | [`runtime.py`](hybridevo/harness/runtime.py)、[`proxy.py`](hybridevo/harness/proxy.py)、[`resolver.py`](hybridevo/harness/resolver.py) |
| **冻结执行模型** | 接收真实目标、观察和注入的知识，负责理解任务并提出环境动作；模型权重始终不更新。 | [`models.py`](hybridevo/models.py) |
| **优化器** | 与执行模型职责分离。读取压缩后的搜索轨迹（全部失败样本 + 各类代表性成功样本），基于同一父版本提出 `improve` 与 `explore` 两个候选。支持单次 LLM 调用或带工具沙箱的 coding agent，并可选接入面向优化器的经验手册（默认关闭，与给执行模型的知识层用途不同）。 | [`single.py`](hybridevo/proposers/single.py)、[`coding.py`](hybridevo/proposers/coding.py)、[`playbook.md`](hybridevo/proposers/playbook.md) |

> **边界语义说明：** 目标遮蔽属于*输入隔离*——在 ALFWorld 中，执行模型的回复仍原样返回给沙箱内的机制代码，因此不构成“代码永远不可能间接获知目标”的证明。同样，ALFWorld 的动作检查校验的是*输出 provenance（来源）*（动作须来自本步最近一次模型回复，或来自针对原始合法动作集合的确定性解析器，且本步至少调用一次模型），而非证明语义上的独立决策。ScienceWorld 在此基础上还将执行模型的 `thought` 留在宿主侧，并校验官方动作模板与当前可见对象。完整规范见 [`docs/PROTOCOL.md`](docs/PROTOCOL.md)。

### 演化流程与工程设计

- **面向波动的搜索集筛选**：每轮从同一父版本生成 `improve` 和 `explore` 两个候选，按首次搜索成功数、较小确定性 gzip 大小、候选序号排序。多成功 ≥3 题直接接受；多 1–2 题时只重测该候选，两次平均须比缓存的父版本均值至少高 1。存在动作来源违规即拒绝；监控集成绩不参与选择。
- **定期整合（每 5 轮）**：将积累的具体经验提炼为可复用原则或更紧凑的机制代码。整合先经 5 道 smoke 题检验（最多 2 次修复重试），并采用独立接受规则：搜索集最多少成功 2 题，且须减少自然语言 token，或在自然语言 token 不增加的前提下引入新的规范化 AST 控制/调用结构。
- **OS 级沙箱与冻结校验**：候选代码与 coding agent 工具均在 Linux 命名空间中运行（`unshare --user --mount --net --pid`、最小只读根文件系统、`libseccomp`、清空能力集与 `no_new_privs`），运行前须通过 `gate` / `tool-gate` 探针验证；冻结 prompt 与示例 harness 均有 SHA256 校验。

<a id="key-results"></a>
## 核心结果

ALFWorld 成功率（%），冻结执行模型为 **Qwen3-8B**，优化器为 **DeepSeek-V4.1-Flash**：

| 方法 | 种子数 | L1 | L2 | L3 | 崩溃率 ↓ |
|---|---:|---:|---:|---:|---:|
| 初始 harness | – | 53.3 | 47.4 | 43.3 | – |
| Meta-Harness 式演化 | 9 | 91.8 | 20.1 | 11.1 | 89% |
| **HybridEvo** | 20 | 76.7 | 57.4 | 43.6 | 10% |

- **分层定义**：`L1` 为同类型新题；`L2` 为真人编写的目标描述（从 240 条原始评测记录按固定清单清洗汇总 152 条样本）；`L3` 为未见任务类型。
- **统计口径**：*崩溃*指 `L3 < 30%`，或 `L2` 相比初始 harness（`47.4%`）下降超过 10 个百分点。*HybridEvo* 的 20 个种子汇总自三种优化器设置，而非同一配置的 20 次重复；*Meta-Harness 式演化*为本项目实现的自由代码演化对比基线，并非原作者官方复现。
- **权衡说明**：在该设定下，HybridEvo 在同类型新题 `L1` 上低于自由代码演化，但在真人描述 `L2`、未见任务类型 `L3` 和稳定性（崩溃率 10% vs. 89%）上表现明显更好，其中 `L3` 平均水平接近初始 harness。

<a id="quick-start"></a>
## 快速开始

在 **Linux、Python 3.10** 环境的仓库根目录执行：

```bash
umask 077
python3.10 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
python -m hybridevo gate --config configs/fake.example.yaml
python -m hybridevo evolve --config configs/fake.example.yaml
```

上述命令先验证执行沙箱探针，再使用**假 LLM** 和 2 个模拟任务跑完 1 轮演化（不需要 GPU 或模型端点，输出位于 `runs/fake/`）。沙箱依赖 `unshare`、`ldd`、`libseccomp.so.2` 以及启用的非特权用户命名空间。

如需进一步验证工具沙箱、离线单元测试与独立评测入口：

```bash
python -m hybridevo tool-gate --config configs/fake.example.yaml
python -m unittest discover -s tests -v
python -m hybridevo evaluate --config configs/fake.example.yaml
```

> **说明：** 假模型示例仅用于验证软件流程与沙箱边界，**不代表**复现了真实模型性能。如需独立重跑或评测其他版本，请复制配置指定新的 `run_dir`，并在 `evaluate` 时传入 `--harness <path>`。接入真实模型与环境时，请参考 `configs/` 中的示例配置和 `scripts/data.py`。

<a id="code-map"></a>
## 代码导航与复现范围

| 模块 | 主要文件 |
|---|---|
| CLI、配置与模型调用 | [`hybridevo/cli.py`](hybridevo/cli.py)、[`hybridevo/config.py`](hybridevo/config.py)、[`hybridevo/models.py`](hybridevo/models.py) |
| 双层运行时、目标隔离与来源校验 | [`hybridevo/harness/runtime.py`](hybridevo/harness/runtime.py)、[`hybridevo/harness/proxy.py`](hybridevo/harness/proxy.py)、[`hybridevo/harness/resolver.py`](hybridevo/harness/resolver.py)、[`hybridevo/harness/package.py`](hybridevo/harness/package.py) |
| 演化循环与接受规则 | [`hybridevo/evolve/chain.py`](hybridevo/evolve/chain.py)、[`hybridevo/evolve/policy.py`](hybridevo/evolve/policy.py) |
| 优化器、轨迹压缩与可选经验手册 | [`hybridevo/proposers/single.py`](hybridevo/proposers/single.py)、[`hybridevo/proposers/coding.py`](hybridevo/proposers/coding.py)、[`hybridevo/proposers/traces.py`](hybridevo/proposers/traces.py)、[`hybridevo/proposers/playbook.py`](hybridevo/proposers/playbook.py) |
| OS 执行沙箱与工具沙箱 | [`hybridevo/sandbox/runner.py`](hybridevo/sandbox/runner.py)、[`hybridevo/sandbox/tools.py`](hybridevo/sandbox/tools.py)、[`hybridevo/sandbox/gate.py`](hybridevo/sandbox/gate.py)、[`hybridevo/sandbox/tool_gate.py`](hybridevo/sandbox/tool_gate.py) |
| 环境适配与分层评测 | [`hybridevo/envs/alfworld.py`](hybridevo/envs/alfworld.py)、[`hybridevo/envs/scienceworld.py`](hybridevo/envs/scienceworld.py)、[`hybridevo/eval/engine.py`](hybridevo/eval/engine.py)、[`hybridevo/eval/scienceworld.py`](hybridevo/eval/scienceworld.py)、[`hybridevo/eval/metrics.py`](hybridevo/eval/metrics.py) |
| 初始起点、冻结示例与协议文档 | [`baselines/`](baselines/)、[`harnesses/`](harnesses/)、[`configs/`](configs/)、[`docs/PROTOCOL.md`](docs/PROTOCOL.md)、[`docs/PROVENANCE.md`](docs/PROVENANCE.md) |

**复现范围说明：** 本公开仓库包含完整的运行时、沙箱、演化、评测与统计脚本（`scripts/bootstrap_results.py` 接受用户自备的逐种子与逐局 CSV），并提供题目标识清单（`data/`）和 5 份带哈希校验的冻结 harness 示例（`harnesses/`）。仓库**不附带**第三方环境源码、标注正文、模型权重，也不包含完整历史逐种子档案，因此不能直接重建上表的全部历史成绩，但可基于公开代码开展新的实验。对于 ScienceWorld，当前公开版提供环境适配器、更严格的宿主代理以及独立评测入口（`configs/scienceworld.example.yaml`）。

## 许可证与致谢

HybridEvo 自有源码采用 [MIT 许可证](LICENSE)。项目基于 ALFWorld、ScienceWorld，并受到 Meta-Harness、HDA、GEPA、ACE 和 SkillOpt 的启发。第三方依赖、上游许可证与数据重建方法见 [THIRD_PARTY.md](THIRD_PARTY.md)。
