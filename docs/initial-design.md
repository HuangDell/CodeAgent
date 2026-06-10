# 初步设计

本文档描述 Coder 第一阶段的系统设计。目标是把 `mini-swe-agent` 从一个轻量推理 Harness，逐步改造成适合 Code Agent SFT / RL 的训练与评测环境。

## 设计目标

- 复用 `mini-swe-agent` 的最小 agent loop、模型接口、环境接口和轨迹格式。
- 保持 Harness 与 model 解耦，模型可以是 API 模型、vLLM 服务或本地推理模型。
- 优先支持 Python bugfix 和 feature implementation 任务。
- 训练过程默认离线，任务依赖提前准备。
- 所有 episode 可复现、可审计、可导出为 SFT 或 RL 数据。
- 安全策略分层实现：Harness 限制工具，执行环境限制代码运行副作用。

## 系统边界

```text
TaskSpec
  |
  v
EpisodeRunner
  |
  +--> WorkspaceManager
  +--> Agent / Model / Environment
  +--> Tool layer
  +--> TestRunner
  +--> RewardFn
  +--> TrajectoryWriter
  |
  v
Trajectory + Patch + Metrics
```

`mini-swe-agent` 提供可复用基础：

- `DefaultAgent`：线性消息历史、模型查询、动作执行、轨迹保存。
- `Model` 接口：把 messages 转成 assistant message，并解析出 actions。
- `Environment` 接口：执行 action 并返回 observation。
- 环境实现：local、docker、bubblewrap 等。
- 输出格式：`.traj.json`，包含完整 messages、配置和运行结果。

本仓库新增训练层：

- `TaskSpec`：统一任务描述。
- `EpisodeRunner`：单个任务 episode 生命周期。
- `WorkspaceManager`：创建、重置、销毁临时 workspace。
- `TrainingEnvironment`：结构化工具调度、命令限制、测试执行。
- `TrajectoryWriter`：把 mini trajectory 转成训练用 JSONL / parquet。
- `RewardFn`：public / hidden tests、步数、patch size、格式错误等 reward。
- `EvaluationRunner`：批量评测和指标汇总。

## 目录设计

```text
external/mini-swe-agent/
  # git submodule，指向 https://github.com/HuangDell/mini-swe-agent

harness/
  # 训练 Harness 适配层
  # 后续可放 TrainingAgent、TrainingEnvironment、tool registry、runner

tasks/
  # TaskSpec schema、本地样例任务、任务构建工具

training/
  # SFT/RL 数据处理、轨迹过滤、训练脚本

evaluation/
  # benchmark runner、指标汇总、baseline 对比

docs/
  # 设计文档、实验记录、mini-swe-agent 接入说明
```

## 分阶段路线

### Phase 0: 原生 mini-swe-agent 基线

先使用 `mini-swe-agent` 原生 bash-only agent 跑少量 Python 任务，目标是建立 baseline 和理解失败模式。

输出：

- 原生 `.traj.json`
- 生成 patch
- public / hidden test 结果
- 基本 solve rate

这个阶段不做训练，只确认任务格式、环境执行和轨迹记录能跑通。

### Phase 1: 训练 Episode Runner

在本仓库实现训练外壳，不改 mini-swe-agent 核心。

Episode 生命周期：

1. 读取 `TaskSpec`。
2. 准备 clean workspace。
3. 启动 agent。
4. 保存原始 mini trajectory。
5. 计算 diff。
6. 执行 public / hidden tests。
7. 计算 reward。
8. 写出标准化 trajectory record。

该阶段可以继续使用 mini-swe-agent 的 bash 工具，但需要加命令审计、timeout、输出截断和工作目录隔离。

### Phase 2: 结构化工具模式

为了训练稳定的多轮工具调用能力，引入受限工具集合：

- `list_files(path)`
- `read_file(path, start_line?, end_line?)`
- `search(query, path?)`
- `apply_patch(patch)`
- `run_tests(kind)`
- `submit()`

实现方式优先放在本仓库：

- 自定义 model wrapper：暴露多个工具 schema，解析 tool calls 为 `action`。
- 自定义 environment：按 `action.tool_name` 分发到具体工具。
- 继续复用 `DefaultAgent` 的 query / execute / save loop。

只有当 mini-swe-agent 的 tool parsing 需要通用化时，才在 fork 中增加 tool registry 支持。

### Phase 3: SFT 数据生产

从成功轨迹中导出训练样本：

```json
{
  "task_id": "example__bugfix__001",
  "messages": [],
  "patch": "diff --git ...",
  "tests": {
    "public": "passed",
    "hidden": "passed"
  },
  "metrics": {
    "steps": 8,
    "tool_errors": 0
  }
}
```

数据来源：

- 强模型轨迹。
- 人工修复轨迹。
- 已知 patch 反推的定位 / 编辑轨迹。
- 失败后修正轨迹。

SFT 初期重点不是让模型“学会所有 Python”，而是让模型学会：

- 根据 issue 定位文件。
- 读测试失败日志。
- 小步修改。
- 运行验证。
- 在工具格式内稳定行动。

### Phase 4: RL 环境

RL 阶段把 episode runner 包装成可采样环境：

```text
state/messages -> model action -> environment observation -> reward
```

初始 reward：

- hidden tests pass: `+1.0`
- public tests pass: `+0.2`
- tool format error: penalty
- timeout / step limit: penalty
- 修改测试文件或无关大范围 patch: strong penalty

先做 outcome reward 和 rejection sampling，再考虑更复杂的 step-level reward。避免过早引入高噪声 credit assignment。

## TaskSpec 草案

```yaml
id: local__sample_project__bugfix_001
language: python
task_type: bugfix

repo:
  source: local
  path: tasks/repos/sample_project
  base_commit: null

problem_statement: |
  The parser fails when input contains an empty field.

workspace:
  timeout_seconds: 30
  max_steps: 30
  max_patch_bytes: 50000
  allowed_paths:
    - src/
    - tests/

tests:
  public:
    command: pytest tests/test_public.py
    timeout_seconds: 30
  hidden:
    command: pytest tests/test_hidden.py
    timeout_seconds: 30

policy:
  allow_network: false
  allow_shell: false
  allow_modify_tests: false
```

## 安全策略

Harness 限制模型能请求什么动作，但不能完全限制被执行代码的行为。因此安全分层：

MVP：

- 每个 episode 使用临时 workspace。
- 不在源 repo 上直接修改。
- 固定测试命令。
- timeout、输出截断、patch 大小限制、最大步数。
- 训练环境不放 token、私钥和敏感文件。

强化：

- 使用低权限用户运行。
- 加 `resource.setrlimit` 或等价机制限制 CPU、内存、文件大小、进程数。
- 优先尝试 mini-swe-agent 已有的 bubblewrap environment。

正式 RL / 大规模评测：

- Docker / gVisor / Firecracker 等更强隔离。
- 默认关闭网络。
- 固定镜像和依赖。

## 关键设计决策

1. `mini-swe-agent` 作为 submodule，不 vendor 源码。
2. 本仓库先实现训练外壳，避免过早 fork 大量代码。
3. 保留 bash-only 路线作为 baseline，但训练主线转向结构化工具。
4. 轨迹以 messages 为中心，同时补充 task、diff、test、reward、metrics 元数据。
5. 先做评测和数据生产，再做 RL。

## 待验证问题

- Qwen3.5 系列对 OpenAI-compatible tool calling 的稳定性如何？
- 结构化工具模式是否显著优于 bash-only 模式用于 SFT？
- public / hidden tests 的 reward 是否足够稳定？
- bubblewrap 在目标 Linux 训练机上是否可用？
- 任务集应从自建小任务开始，还是直接兼容 SWE-bench 子集？
