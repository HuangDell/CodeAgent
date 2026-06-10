# AGENTS.md

本仓库用于研究 Code Agent 的训练与评测，核心对象是 `Harness + model` 的闭环系统。

## 项目方向

- 优先服务研究目标，而不是产品化 Agent。
- 第一阶段基于 `mini-swe-agent` 的轻量 Harness 思路推进。
- 目标模型为开源权重模型，优先 Qwen Coder / Qwen3.5 系列。
- 目标任务为 Python bugfix 和 feature implementation。
- 训练和评测默认离线，不依赖运行时网络访问。

## 工程原则

- Harness 与模型后端解耦，避免把训练逻辑绑定到某个 API 或产品。
- 优先结构化工具接口，不在早期开放任意 shell。
- 所有 episode 都应记录可复现轨迹，包括 prompt、tool call、observation、patch、测试结果和 reward。
- 训练任务、验证任务和最终评测任务必须分离。
- public tests 可进入交互反馈，hidden tests 只用于 reward 或最终评测。
- 安全边界不能只依赖 prompt；测试执行需要 timeout、资源限制和隔离环境。

## 代码与文档约定

- 新增代码优先使用 Python。
- 目录、模块和配置命名保持清晰直接，避免过早抽象。
- 文档可以使用中文，代码标识符和配置键使用英文。
- 训练产物、模型权重、日志和临时任务 workspace 不应提交到 git。
- 改动应尽量小步、可验证，并保留实验可复现性。

## 代码运行环境

- 环境没有支持运行的模型训练或者推理的GPU资源，禁止执行模型训练或者推理脚本
- Python 虚拟环境: ./.venv

## Submodule 约定

- `external/mini-swe-agent` 是 git submodule，指向 `https://github.com/HuangDell/mini-swe-agent`。
- 默认不要直接把训练框架逻辑写入 submodule。
- 优先在本仓库实现 adapter、runner、trajectory、reward、task schema 和 evaluation。
- 需要修改 mini-swe-agent 本体时，先判断该改动是否通用；通用改动进入 fork 分支，本仓库只更新 submodule commit。
- 不要把 submodule 源码复制进主仓库普通目录。

## 推荐初始结构

```text
external/mini-swe-agent/
harness/      # agent loop、工具、环境、runner
tasks/        # TaskSpec 与样例任务
training/     # SFT/RL 数据处理和训练脚本
evaluation/   # 评测 runner 和指标汇总
docs/         # 设计文档、实验记录
scripts/      # 本地开发脚本
```
