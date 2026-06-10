# Harness

训练 Harness 适配层。

当前已实现第一版 `TaskSpec + EpisodeRunner`：

- 从 JSON / YAML 文件加载 `TaskSpec`。YAML 需要环境中安装 `PyYAML`。
- 复制 local repo 到临时 workspace。
- 初始化 baseline git commit。
- 通过 agent callback 修改 workspace。
- 生成 patch 和 changed files。
- 运行 public / hidden tests。
- 计算 MVP reward 和 status。
- 写出 `episode.json`、`patch.diff` 和 `raw_trajectory.json`。
- 提供 `metadata_mock_agent`，用于无模型 smoke test。
- 提供 `MiniSweAgentAdapter`，用于把 mini-swe-agent 包装为 `EpisodeRunner` callback。
- 提供 `scripts/run_episode.py`，用于从命令行运行单个任务。

本地 smoke test：

```bash
./.venv/bin/python scripts/run_episode.py \
  --task tasks/examples/add_bug/task.json \
  --agent mock
```

后续计划包含：

- `EpisodeRunner`：单个任务的运行生命周期。
- `WorkspaceManager`：创建和清理临时 workspace。
- `TrainingAgent`：复用或扩展 mini-swe-agent 的 `DefaultAgent`。
- `TrainingEnvironment`：结构化工具分发和执行限制。
- `ToolRegistry`：`list_files`、`read_file`、`search`、`apply_patch`、`run_tests`、`submit`。
- `TrajectoryWriter`：保存 raw trajectory 和标准化训练记录。
- `RewardFn`：根据测试、patch 和运行状态计算 reward。

初期原则：优先在本仓库实现 adapter，不直接修改 `external/mini-swe-agent`。
