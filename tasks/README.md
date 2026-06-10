# Tasks

任务定义与样例任务目录。

第一阶段任务类型：

- Python bugfix。
- Python feature implementation。

每个任务需要包含：

- `TaskSpec`。
- clean repo 或 repo snapshot。
- problem statement。
- public tests。
- hidden tests。
- timeout、max steps、patch limit。

训练任务、验证任务和最终评测任务必须分离。

## Lightweight benchmark

第一版轻量级 benchmark 位于 `tasks/benchmarks/`：

- `smoke/`：5 个 easy 任务，用于快速检查读文件、改代码、跑测试、提交等基础 agent 行为。
- `local_python/`：8 个 medium/hard 任务，用于测试边界条件、跨文件定位、状态更新和小型 feature/bugfix 能力。

这些任务都使用本地自包含 repo 和 pytest，不依赖 Docker、外部网络或第三方运行时服务。
