# Coder

Coder 是一个面向 Code Agent 训练与评测的研究框架。项目目标不是先做一个完整的产品型编程助手，而是系统性研究 `Harness + model` 这种 Code Agent 形态：Harness 提供工具、环境、记忆、轨迹记录和评测闭环，模型作为核心决策者在多轮工具交互中完成真实代码任务。

当前重点场景：

- 开源权重模型，例如 Qwen Coder / Qwen3.5 系列。
- Python 代码任务，优先覆盖 bugfix 和 feature implementation。
- 离线训练环境，训练过程默认不联网。
- 单机多卡训练资源，目标环境为 4x H200。
- 研究框架优先，强调可观测、可复现、可替换，而不是复杂产品功能。

## 当前接入状态

本仓库通过 git submodule 接入你的 `mini-swe-agent` fork：

```text
external/mini-swe-agent -> https://github.com/HuangDell/mini-swe-agent
```

接入原则：

- `external/mini-swe-agent` 保持为上游 / fork 代码边界。
- 本仓库优先实现训练层、任务层、评测层和适配层。
- 只有当改动具备通用价值，或 mini-swe-agent 当前接口无法支撑训练需求时，才修改 submodule 内代码。
- 修改 submodule 时应在你的 fork 中创建分支并提交，然后由本仓库更新 submodule commit 指针。

首次拉取本仓库后需要初始化 submodule：

```bash
git submodule update --init --recursive
```

## 快速运行

第一版已经支持从 `TaskSpec` 跑一个本地 episode。离线 smoke test 使用 mock agent：

```bash
./.venv/bin/python scripts/run_episode.py \
  --task tasks/examples/add_bug/task.json \
  --agent mock
```

输出写入：

```text
outputs/episodes/<task_id>/
  episode.json
  patch.diff
  raw_trajectory.json
```

接入真实 `mini-swe-agent` 前，需要在虚拟环境中安装 submodule 包及其依赖：

```bash
./.venv/bin/pip install -e external/mini-swe-agent
```

然后可以使用 mini adapter：

```bash
./.venv/bin/python scripts/run_episode.py \
  --task tasks/examples/add_bug/task.json \
  --agent mini \
  --model <model-name>
```

本地轻量级 benchmark 位于 `tasks/benchmarks/`，用于日常迭代而不是替代 SWE-bench：

```bash
bash scripts/run_local_benchmark.sh
```

也可以直接按 suite / difficulty 过滤：

```bash
./.venv/bin/python scripts/run_local_benchmark.py \
  --suite local_python \
  --difficulty medium \
  --agent mini \
  --model openai/Qwen3 \
  --model-class litellm_textbased \
  --config mini_textbased.yaml \
  --model-kwarg temperature=0 \
  --model-kwarg max_tokens=4096 \
  --model-kwarg timeout=180
```

## 核心问题

本项目希望回答几个具体问题：

1. 如何把推理时 Code Agent Harness 改造成可训练环境？
2. 如何收集高质量多轮工具调用轨迹，用于 SFT 和 RL？
3. 如何在真实代码仓库中安全、可复现地运行模型生成的代码修改？
4. 如何区分模型能力、Harness 设计、任务难度和评测噪声？
5. 如何评价一个训练后的 Code Agent 是否真的具备软件工程能力？

## 技术路线

### 1. Harness 起点

第一阶段选择 `mini-swe-agent` 作为轻量级 Harness 起点，并在其基础上做训练向改造。

选择原因：

- 核心 agent loop 简洁，便于理解和修改。
- 和 SWE-bench / SWE-agent 生态的任务形式接近。
- 适合研究工具协议、环境反馈和多轮决策，而不是陷入大型平台工程。
- 便于替换模型后端，例如 OpenAI-compatible API、vLLM、本地 Hugging Face 模型。

不直接选择 Claude Code 作为训练 Harness。Claude Code 可以作为强基线、轨迹参考或人工辅助工具，但由于闭源、不可控、难以完整复现，不适合作为训练基础设施。

### 2. Harness 训练向改造

训练 Harness 需要在普通推理 Harness 之外增加以下能力：

- 统一任务格式：repo snapshot、problem statement、public tests、hidden tests、timeout、max steps。
- 结构化工具接口：`list_files`、`read_file`、`search`、`apply_patch`、`run_tests`、`submit`。
- 完整轨迹记录：prompt、assistant action、tool observation、patch、测试输出、token、耗时、reward。
- 模型后端解耦：支持 API 模型、vLLM serving、本地模型推理。
- reward 插件：public test、hidden test、patch size、step count、tool error、timeout。
- 失败样本保留：用于分析、数据过滤、反思轨迹生成和后续 SFT。

第一版不开放任意 shell。模型只能通过结构化工具修改代码和运行预配置测试命令，降低训练早期的安全风险和策略空间复杂度。

### 3. 安全执行环境

Harness 可以限制模型能调用哪些工具，但不能作为唯一安全边界。模型修改后的 Python 代码会在测试过程中被执行，因此仍需要运行时隔离。

分阶段策略：

1. MVP 阶段：临时 workspace、固定测试命令、timeout、输出截断、patch 大小限制、episode 步数限制、低权限运行。
2. 强化阶段：引入 `bubblewrap`、`nsjail` 或 Linux namespace 做轻量隔离。
3. 大规模 RL / 正式评测阶段：使用 Docker 或更强隔离方案，默认关闭网络，限制 CPU、内存、磁盘和进程数。

训练时默认不联网，依赖应提前固化进镜像或任务环境。

### 4. 数据与训练

训练流程采用从易到难的路线：

1. 先建设评测和轨迹采集系统。
2. 使用强模型、人工修复和已有 patch 生成 SFT 轨迹。
3. 对开源权重模型做工具调用格式和多轮修复策略的 SFT。
4. 用测试反馈做 rejection sampling 或 outcome filtering。
5. 在稳定任务环境上尝试 RL，reward 主要来自 hidden tests pass。

推荐训练数据形态是完整多轮轨迹，而不是单轮代码 diff：

```text
system: 工具协议、行为约束、任务目标
user: issue / feature request
assistant: 选择工具并给出参数
tool: 文件内容 / 搜索结果 / 测试失败日志
assistant: 根据反馈继续定位和修改
tool: 测试结果
assistant: submit
```

### 5. 评测体系

评测分三层：

- 公开基准：SWE-bench Lite / Verified、Aider Polyglot Benchmark、Terminal-Bench。
- 私有任务集：自建 Python bugfix / feature tasks，包含 public tests 和 hidden tests。
- Harness 指标：solve rate、hidden test pass rate、工具格式错误率、平均步数、平均 token、平均耗时、patch 大小、无关文件修改比例。

重要原则：

- 训练任务和评测任务必须分离。
- public tests 可用于模型迭代，hidden tests 只用于 reward / final evaluation。
- 同一个模型应在不同 Harness 下评测，同一个 Harness 也应比较不同模型。
- Claude Code、SWE-agent、强 API 模型可以作为外部 baseline。

## 第一阶段 MVP

第一阶段目标是跑通一个最小但完整的闭环：

1. 接入或 fork `mini-swe-agent`。
2. 定义 `TaskSpec`。
3. 实现结构化工具集合。
4. 实现 episode runner。
5. 记录 JSONL trajectory。
6. 支持固定 public / hidden test command。
7. 构建 20-50 个 Python 小型 bugfix / feature 任务。
8. 使用强模型跑 baseline。
9. 导出可用于 SFT 的成功轨迹。

建议初始目录结构：

```text
coder/
  external/mini-swe-agent/ # mini-swe-agent fork，git submodule
  harness/              # agent loop、工具、环境、runner
  tasks/                # 任务定义与本地样例
  training/             # SFT / RL 数据处理和训练脚本
  evaluation/           # benchmark runner、指标汇总
  docs/                 # 设计文档和实验记录
  scripts/              # 本地开发脚本
```

## 参考方向

优先阅读和复现：

- SWE-bench: Can Language Models Resolve Real-World GitHub Issues?
- SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering
- Agentless: Demystifying LLM-based Software Engineering Agents
- AutoCodeRover
- CodeRL: Mastering Code Generation through Pretrained Models and Deep Reinforcement Learning
- ReAct: Synergizing Reasoning and Acting in Language Models
- Reflexion: Language Agents with Verbal Reinforcement Learning
- OpenHands
- SWE-Gym 及相关 SWE-bench training environment 工作
