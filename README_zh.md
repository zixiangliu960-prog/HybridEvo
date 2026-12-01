<h1 align="center">HybridEvo</h1>
<p align="center"><strong>让代码与知识共同演化的 Agent Harness 框架</strong></p>
<p align="center">
  <a href="README.md">English</a> ·
  <a href="#architecture">架构</a> ·
  <a href="#key-results">核心结果</a> ·
  <a href="#quick-start">快速开始</a>
</p>

**模型权重保持不变，让围绕模型的 Agent 系统持续改进。** HybridEvo 演化的是 *harness*：支持大模型与环境交互的代码和知识。

自由改写代码容易把针对特定任务的捷径固化为脆弱的程序。我们的思路是将**“如何工作”与“知道什么”分开演化**，并保留执行模型在任务决策中的作用。

<a id="architecture"></a>
## 架构与思路

<p align="center">
  <img src="docs/assets/overview.svg" width="1100" alt="HybridEvo 架构：机制代码与自然语言知识经可信宿主支持冻结的执行模型；优化器从搜索轨迹中提出并筛选对两层的改进。">
</p>

- **机制层**负责探索、上下文管理、状态维护和避免循环；宿主遮蔽提供给机制代码的目标输入。
- **知识层**用自然语言保存可复用的原则和任务经验，由宿主注入执行模型的请求。
- **执行模型**接收真实目标并提出动作，权重保持冻结；宿主校验动作来源，候选代码在沙箱中运行。

优化器读取搜索轨迹，提出改进与探索两类候选，经评估后决定是否更新 harness；定期整合把具体经验提炼为可复用的原则。优化器支持单次 LLM 调用和 coding agent，也可加入经验手册辅助优化。

仓库提供 **ALFWorld** 和 **ScienceWorld** 环境适配。

<a id="key-results"></a>
## 核心结果

ALFWorld 成功率（%），执行模型为 **Qwen3-8B**，优化器为 **DeepSeek-V4.1-Flash**：

| 方法 | 种子数 | L1 | L2 | L3 | 崩溃率 ↓ |
|---|---:|---:|---:|---:|---:|
| 初始 harness | – | 53.3 | 47.4 | 43.3 | – |
| Meta-Harness 式演化 | 9 | 91.8 | 20.1 | 11.1 | 89% |
| **HybridEvo** | 20 | **76.7** | **57.4** | **43.6** | **10%** |

L1：同类型新题；L2：真人编写的目标描述；L3：未见任务类型。HybridEvo 汇总三种优化器设置下的 20 个种子。崩溃指 L3 < 30%，或 L2 比初始 harness 低超过 10 个百分点。

HybridEvo 提升了新题和真人目标描述上的表现，同时保留了初始 harness 在未见任务类型上的平均水平。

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

示例使用**假 LLM** 和模拟任务跑一轮演化，不需要 GPU 或模型端点。沙箱需要 `unshare`、`ldd`、`libseccomp.so.2`，并启用非特权用户命名空间。产物位于 `runs/fake/`，用于检查软件流程，不代表模型性能。

接入真实模型和环境时，在 `configs/` 的示例配置中设置模型端点及本地环境路径。

## 许可证与致谢

HybridEvo 自有源码采用 [MIT 许可证](LICENSE)。项目基于 ALFWorld、ScienceWorld，并受到 Meta-Harness、HDA、GEPA、ACE 和 SkillOpt 的启发。仓库不附带第三方环境代码、数据集或模型权重。
