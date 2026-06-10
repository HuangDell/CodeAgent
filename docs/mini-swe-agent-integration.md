# mini-swe-agent 接入说明

本仓库通过 git submodule 接入你的 fork：

```text
external/mini-swe-agent
url: https://github.com/HuangDell/mini-swe-agent
```

当前 submodule 指向：

```text
adfe20233d456104c38c3129161b54f0fd39f2c7
```

## 初始化与更新

首次 clone 本仓库后：

```bash
git submodule update --init --recursive
```

更新 submodule 到 fork 的新 commit：

```bash
cd external/mini-swe-agent
git fetch
git checkout <commit-or-branch>
cd ../..
git add external/mini-swe-agent
git commit -m "Update mini-swe-agent submodule"
```

如果需要修改 mini-swe-agent 本体：

```bash
cd external/mini-swe-agent
git switch -c <branch-name>
# edit, test, commit
git push origin <branch-name>
cd ../..
git add external/mini-swe-agent
```

主仓库提交的是 submodule commit 指针，不是 mini-swe-agent 的完整源码。

## 已确认的关键接口

### Agent loop

`external/mini-swe-agent/src/minisweagent/agents/default.py`

`DefaultAgent` 的核心流程：

```text
run()
  -> add system/user messages
  -> step() loop
       -> query model
       -> execute actions in environment
       -> append observations
       -> save trajectory
```

这个 loop 对训练很有价值，因为它的 messages 就是完整轨迹。我们可以优先复用它，而不是一开始重写 agent loop。

### Environment

`external/mini-swe-agent/src/minisweagent/environments/local.py`

默认 `LocalEnvironment` 使用 `subprocess.run(shell=True)` 执行 action 中的 `command`。

训练阶段不能长期依赖这个环境直接执行任意 shell。我们会逐步替换为：

- 受限命令环境。
- 结构化工具 environment。
- bubblewrap / docker 隔离环境。

mini-swe-agent 已包含实验性 bubblewrap environment：

```text
external/mini-swe-agent/src/minisweagent/environments/extra/bubblewrap.py
```

这可以作为 Linux 训练机上的轻量隔离候选。

### Model

`external/mini-swe-agent/src/minisweagent/models/litellm_model.py`

默认 `LitellmModel` 通过 LiteLLM 调用模型，并暴露单个 `bash` tool。

当前 tool parser 位于：

```text
external/mini-swe-agent/src/minisweagent/models/utils/actions_toolcall.py
```

它目前强绑定 `bash` 工具。结构化工具阶段有两个选择：

1. 在本仓库实现新的 model wrapper，兼容 mini 的 `Model` 接口。
2. 在 fork 中把 `BASH_TOOL` 和 parser 泛化为 tool registry。

优先采用方案 1，等需求稳定后再决定是否把通用能力沉到 fork。

### Trajectory

mini-swe-agent 输出 `.traj.json`，格式说明在：

```text
external/mini-swe-agent/docs/usage/output_files.md
```

训练层需要保留原始 `.traj.json`，同时导出标准化记录：

```text
raw trajectory
normalized messages
task metadata
generated patch
public / hidden test results
reward
metrics
```

## 接入策略

### 放在本仓库的内容

- TaskSpec schema。
- EpisodeRunner。
- WorkspaceManager。
- TrajectoryWriter。
- RewardFn。
- EvaluationRunner。
- 结构化工具实现。
- Qwen / vLLM 适配配置。
- SFT / RL 数据处理。

### 放在 mini-swe-agent fork 的内容

只放通用的 Harness 能力，例如：

- 通用 tool registry。
- 更通用的 environment lifecycle hook。
- 更完整的 sandbox backend。
- upstream bugfix。

不要把本项目特有的训练数据格式、reward 逻辑或实验配置放进 submodule。

## 第一阶段实验路径

1. 安装 submodule 的 Python package。
2. 用原生 mini-swe-agent 跑一个本地 Python bugfix 样例。
3. 保存 `.traj.json`。
4. 在本仓库实现 runner 读取该轨迹并计算 patch / tests / reward。
5. 再引入结构化工具环境。

## 风险

- mini-swe-agent v2 强调 bash-only，和我们早期“结构化工具优先”的训练目标不同。
- Qwen tool calling 稳定性需要单独验证。
- 如果直接训练 bash-only 行为，模型可能学会不稳定 shell trick，而不是可控的软件工程动作。
- 如果过早修改 fork，后续会难以区分 upstream 能力和本项目训练能力。

因此第一阶段保持双轨：

- bash-only：作为 baseline 和轨迹参考。
- structured tools：作为训练主线。
