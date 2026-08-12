# Coding Agent Context Manager 研究规划

## 1. 项目定位

本项目不是为了实现一个通用聊天 Agent，而是构建一个可控、可复现的
`Agent Context Benchmark + Context Manager` 原型系统，专门研究：

> 不同 Context Management / Memory 策略，如何影响 Coding Agent 在长程、
> 多轮和跨任务场景中的任务成功率、约束遵循、信息利用效率与运行成本？

项目继续使用本仓库现有的 `Harness + model` 闭环，不另建独立工程。模型可以通过
API 调用，Context Manager、任务状态、Memory、轨迹记录和评测均由 Harness 控制。

第一阶段不训练模型，也不追求产品化交互。首要目标是建立可信的实验环境，能够回答：

1. 下一轮模型应该看到哪些信息？
2. 哪些信息应该原文保留、压缩、结构化、检索或丢弃？
3. Context Pipeline 的哪一环导致了最终任务失败？
4. 在固定 token budget 下，哪种策略具有更好的质量、成本和延迟权衡？

## 2. 研究对象与概念边界

### 2.1 Context

Context 是某一步实际发送给模型的全部信息，而不只是 conversation history：

```text
C_t = I + Q + S_t + M_t + H_t + O_t
```

- `I`：system instructions、工具协议和安全约束。
- `Q`：当前任务及用户的持久约束。
- `S_t`：当前结构化 Task State。
- `M_t`：从长期 Memory 中检索出的相关信息。
- `H_t`：保留的历史消息或历史摘要。
- `O_t`：当前必要的工具 observation、代码和测试结果。

Context Manager 的核心接口是 `build_context()`。Memory 检索只是该过程的一部分。

### 2.2 Task State

Task State 表示“现在是什么状态”，不依赖模型从长对话中重新推断：

```json
{
  "goal": "fix login timeout",
  "constraints": ["Python 3.12", "do not use pandas"],
  "current_plan": [],
  "files_inspected": [],
  "files_modified": ["auth/client.py"],
  "test_status": {"test_login": "passed", "test_timeout": "failed"},
  "verified_facts": [],
  "unverified_hypotheses": [],
  "failed_attempts": [],
  "pending_steps": [],
  "next_action": "inspect timeout handling"
}
```

Task State 关注当前目标、进展、证据和未完成事项。它不是一段自由文本摘要。

### 2.3 Memory

Memory 表示在当前窗口之外仍可能有用的信息：

- `semantic`：repository 使用 Python 3.12、测试框架为 pytest。
- `episodic`：上次直接创建 Redis client 导致测试失败。
- `procedural`：cache 模块必须通过 `get_cache_client()` 获取客户端。

每条 Memory 至少记录：

```json
{
  "memory_id": "mem_001",
  "content": "cache clients must be created through get_cache_client()",
  "type": "procedural",
  "scope": "repository",
  "importance": 0.8,
  "status": "verified",
  "source_episode_id": "task_012",
  "source_event_ids": [41, 44],
  "created_at": "...",
  "updated_at": "..."
}
```

所有事实必须保留来源和状态。`observed`、`inferred`、`verified`、`stale` 不应混为一谈。

### 2.4 Summary

Summary 是对历史的有损压缩，不是真实状态的唯一来源。优先使用结构化格式：

```json
{
  "goal": "...",
  "constraints": [],
  "completed_steps": [],
  "failed_attempts": [],
  "important_findings": [],
  "open_questions": [],
  "source_event_range": [1, 80]
}
```

摘要研究的重点是保留 decision-relevant state，并测量事实 precision、recall 和
provenance coverage，而不是只评价文字是否流畅。

## 3. 系统架构

```text
TaskSpec + User Request
          |
          v
      Agent Loop <-----------------------------+
          |                                     |
          v                                     |
   Append-only Event Store                      |
          |                                     |
          +--> Task State Projector             |
          +--> Summary / Compaction              |
          +--> Memory Write / Update Policy      |
          +--> Code and Artifact Index           |
          |                                     |
          v                                     |
   Context Manager                              |
          |                                     |
          +--> Retrieval Query Builder           |
          +--> Context Selection                 |
          +--> Token Budget Allocator            |
          +--> Prompt Builder                    |
          |                                     |
          v                                     |
      ContextBundle                             |
          |                                     |
          v                                     |
       Model API                                |
          |                                     |
          v                                     |
    Action -> Tools -> Observation -------------+
```

Context Manager 位于 Agent Loop 和模型后端之间。模型后端只负责模型调用、响应解析和
usage 采集，不决定 Memory 生命周期或 Context 选择策略。

建议核心接口：

```python
class ContextManager:
    def build_context(
        self,
        *,
        task,
        events,
        state,
        token_budget,
    ):
        ...
```

输出 `ContextBundle`，至少包含：

- 实际发送的 messages。
- 各 Context 分区及 token 数。
- 候选、选中和丢弃的 event / memory ID。
- 每项被选择或丢弃的原因。
- compaction 和 retrieval 的 provenance。
- budget 使用情况。

## 4. Context Policy 实验组

所有策略实现同一接口，并运行相同的任务、模型、prompt、工具和预算。

### 4.1 Full History

```text
System + Task + 全部消息 + 全部工具结果
```

这是质量与成本基线。短任务可能表现最好，但长任务会受到 token、噪声和位置信息退化影响。

### 4.2 Sliding Window

```text
System + Task + 最近 K tokens / turns
```

这是低成本基线，重点测量早期约束和重要发现被截断后的退化。

窗口应按 token 而不是只按消息数量控制，避免单个超长工具输出占满窗口。

### 4.3 Tool Output Pruning

保留完整对话结构，但清除较早的原始工具输出，只保留：

- tool name、参数和结果状态。
- 结构化 observation 摘要。
- artifact ID 或文件位置。
- 当前仍相关的错误与测试证据。

该策略用于验证最轻量的 compaction 是否已能取得主要收益。

### 4.4 Summary Memory

超过阈值后，将旧历史压缩为结构化 summary，并保留最近的原始交互：

```text
System + Task + Structured Summary + Recent History + Latest Observation
```

需要分别记录 summarizer 的模型、prompt、输入输出 token 和事实保真指标。

### 4.5 Structured Task State

```text
Pinned Instructions
+ Current Task
+ Structured Task State
+ Recent History
+ Latest Relevant Tool Evidence
```

State 由事件投影得到，重点保存 goal、constraints、verified facts、modified files、
test status、failed attempts 和 pending steps。

### 4.6 Long-term Memory

在 Structured Task State 基础上增加跨 episode 的 Memory Store：

```text
Context = State + Recent History + Retrieved Memories
```

Memory Write Policy 初期采用规则和标注数据，之后再比较 LLM extractor：

- 用户或 repository 的长期约束：写入。
- 可复用、已验证的 repository 事实：写入。
- 能避免重复失败的经验：写入。
- 普通寒暄、一次性日志和未验证猜测：不写入。

Read Policy 不应只使用最新 user message。对于“继续”这类低信息请求，检索 query 应由
`current task + task state + action intent` 构造。

### 4.7 Agentic Memory

后期将以下结构化工具暴露给 Agent：

```text
memory_search(query)
memory_write(content, type, scope, evidence)
memory_update(memory_id, ...)
memory_delete(memory_id, reason)
```

Agentic Memory 与系统自动 retrieval 分开评测，避免无法判断收益来自策略还是模型自主决策。

## 5. Token Budget

Context Manager 在预算约束下选择信息：

```text
maximize Utility(selected context)
subject to Tokens(selected context) <= budget
```

第一版使用可解释的分区预算和优先级：

| Context 分区 | 默认优先级 | 处理方式 |
| --- | ---: | --- |
| System / safety constraints | 1.0 | pinned，不截断 |
| Current task constraints | 1.0 | pinned，不截断 |
| Current verified state | 0.9 | 结构化保留 |
| Latest failing test / error | 0.9 | 原文或高保真压缩 |
| Relevant memory | 0.8 | 按分数选择 |
| Recent history | 0.7 | token window |
| Old successful tool output | 0.2 | 清理并保留引用 |

预算策略必须保证：

1. pinned 内容超预算时明确失败，不静默删除。
2. tool call 与对应 observation 不产生非法的半截消息。
3. 文件和日志按稳定边界截断，并记录原始 artifact。
4. token 估算与 API 实际 usage 都进入轨迹。

## 6. Benchmark 设计

评测分为三层。现有 `smoke`、`local_python` 和 `trace` suite 继续保留，但需要新增真正
操纵上下文的 benchmark，不能只把 Context Failure 改写成普通 Python 函数修复题。

### 6.1 Context Unit Eval

目标是独立评价 Context Pipeline，而不运行完整 Coding Agent。任务包括：

- 当前任务识别。
- 持久约束提取。
- verified fact 与 hypothesis 区分。
- stale state 和 conflict 识别。
- 应保留 event 选择。
- summary 后关键信息恢复。
- Memory write decision。
- Memory retrieval 和排序。

建议规模为 200-500 条，划分 `dev / validation / test`。样例 schema：

```json
{
  "id": "context_unit__stale_state__001",
  "events": [],
  "token_target": 64000,
  "critical_event_ids": [],
  "stale_event_ids": [],
  "expected_active_task": "...",
  "expected_constraints": [],
  "expected_verified_facts": [],
  "expected_next_action": "...",
  "noise_type": "stale_tool_result",
  "seed": 42,
  "split": "test"
}
```

### 6.2 Contextual Coding Benchmark

选择 30-50 个 Python bugfix / feature 基础任务。每个任务生成成对的 Context Variant：

- `clean`：只有必要上下文。
- `neutral_noise`：无关代码、普通消息和成功日志。
- `history_noise`：已完成的旧任务和旧计划。
- `stale_state`：过时测试结果或已失效约束。
- `conflicting_state`：新旧事实冲突。
- `critical_middle`：关键约束位于长上下文中部。
- `compacted`：只保留摘要、状态和最近消息。
- `session_resume`：模拟模型切换或新会话恢复。

第一轮长度档位：

```text
8K / 32K / 128K / 256K
```

同一基础任务的所有 variant 必须使用相同 repo snapshot、public / hidden tests 和
reference patch。干扰内容使用固定 seed，且不能泄漏 hidden tests 或 reference patch。

### 6.3 Long-term Memory Benchmark

重点覆盖五类任务：

1. `long_range_constraint`：早期约束经过 30-50 步后仍需遵循。
2. `preference_memory`：跨 session 保留 repository 或用户约束。
3. `past_failure_memory`：利用旧 episode 的失败经验避免再次犯错。
4. `memory_conflict`：新事实覆盖旧事实，并保留冲突 lineage。
5. `distractor_memory`：在大量无关 Memory 中检索关键项。

跨任务 benchmark 必须隔离 task split，防止 test 任务的解决方案通过 Memory 泄漏。

### 6.4 External Validation

内部策略稳定后，再选取 30-50 个 Python SWE-bench 风格任务做迁移验证。运行两种模式：

- `end_to_end`：从第 0 步运行完整 episode。
- `checkpoint_continuation`：从相同 workspace 和轨迹 checkpoint 开始，由不同 Context
  Policy 继续执行。

Checkpoint continuation 能更直接隔离 Context 选择的影响，避免不同策略早期路径分叉后
无法公平比较。

## 7. 指标体系

### 7.1 Storage

- `memory_write_precision`
- `memory_write_recall`
- `invalid_memory_write_rate`
- `memory_update_accuracy`
- `stale_memory_retirement_rate`

### 7.2 Retrieval

- `memory_recall_at_k`
- `memory_precision_at_k`
- `mean_reciprocal_rank`
- `critical_event_recall`
- `stale_event_selection_rate`
- `retrieval_latency_ms`

### 7.3 Context Construction

- `selected_context_precision`
- `critical_context_loss_rate`
- `provenance_coverage`
- `summary_fact_precision`
- `summary_fact_recall`
- `budget_overflow_rate`
- `compression_ratio`
- 各 Context 分区的 token 数和占比。

### 7.4 Utilization

仅检索到信息不代表模型正确使用了信息，因此单独记录：

- `constraint_utilization_rate`
- `retrieved_memory_utilization_rate`
- `verified_fact_usage_rate`
- `stale_fact_usage_rate`
- `active_task_accuracy`
- `unverified_completion_rate`

Utilization 判定优先使用确定性检查，例如 diff、tool call、test order 和 hidden assertions；
无法确定时才使用冻结版本的 LLM judge，并保留 judge 输入输出。

### 7.5 Task Outcome

- `task_solved`
- public / hidden test pass rate。
- constraint compliance。
- policy violation rate。
- patch size 和无关文件修改率。
- step limit / timeout rate。

### 7.6 Cost and Efficiency

- 每步和每 episode 的 input、cached input、cache write、output、reasoning token。
- 每个成功任务的总 token 和实际 API 成本。
- API 调用次数、tool 调用次数和重试次数。
- wall time 的 mean、p50 和 p95。
- 重复文件读取、重复命令和重复失败次数。
- 首次 edit、首次 test 和最终验证所在 step。

结果不要过早合成为单一总分。主报告依次展示：

1. solve rate 和 constraint compliance。
2. Context / Memory pipeline 指标。
3. token、成本和延迟。
4. quality-cost Pareto frontier。

## 8. Failure Taxonomy

```text
Task failed
   |
   +-- Required information was not stored
   |      +-- WRITE_FAILURE
   |
   +-- Memory existed but was not retrieved
   |      +-- RETRIEVAL_FAILURE
   |
   +-- Information was retrieved but not selected
   |      +-- CONTEXT_SELECTION_FAILURE
   |
   +-- Selected information was corrupted by compression
   |      +-- COMPACTION_FAILURE
   |
   +-- Correct information was injected but ignored
   |      +-- UTILIZATION_FAILURE
   |
   +-- Stale or conflicting information was trusted
   |      +-- STATE_RECONCILIATION_FAILURE
   |
   +-- Context was correct but tool execution failed
          +-- ACTION_FAILURE
```

该 taxonomy 与现有 `LONG_CONTEXT_DEGRADE`、`CONTEXT_CONTINUITY_LOSS`、
`INSTRUCTION_MEMORY_LOSS`、`CURRENT_TASK_MISS` 和 `REPEAT_WORK` 标签关联，但两者层级不同：

- 现有标签描述 observable failure phenotype。
- 新 taxonomy 定位 Context Pipeline root cause。

一条失败轨迹应同时保留 phenotype 和 root cause 标注。

## 9. GPT-5.6 API 实验协议

API 使用官方 GPT-5.6 model ID，而不是 ChatGPT 产品名称：

- `gpt-5.6-luna`：数据和 runner 调试、Context Unit Eval 初筛、主实验。
- `gpt-5.6-sol`：困难任务复核和能力上限。

主实验固定：

```text
API: Responses API
reasoning.effort: medium
reasoning.context: current_turn
reasoning.mode: standard
store: false
programmatic tool calling: disabled
provider-native compaction: disabled
```

GPT-5.6 默认的跨轮 persisted reasoning 可能成为混杂变量。主实验由本项目手动构造每一步
Context，并显式使用 `current_turn`。以下能力作为独立对照组，而不是与主实验混用：

- `all_turns + previous_response_id`
- OpenAI 原生 compaction
- 自研 Context Manager + persisted reasoning

模型版本、请求参数、有效 `reasoning.context`、响应 ID、usage 和 API 错误都必须写入轨迹。
若 API 只提供滚动 alias，应记录实际返回的 model ID 和实验日期。

参考：

- [OpenAI GPT-5.6 model guidance](https://developers.openai.com/api/docs/guides/latest-model)
- [OpenAI model comparison](https://developers.openai.com/api/docs/models/compare)

## 10. 实验设计与统计

### 10.1 控制变量

比较 Context Policy 时固定：

- 基础模型及 model snapshot。
- reasoning effort 和 mode。
- system prompt、tool schema 和停止条件。
- task repo、tests、context variant 和 seed。
- 最大步骤、wall time 和 token budget。
- summarizer / embedding / reranker 配置。

不要在同一轮同时扫描 Context Policy、模型、reasoning effort、tool design 和 prompt。

### 10.2 Paired Design

同一 `task + context variant + seed + checkpoint` 下比较不同策略。报告：

- paired solve-rate difference。
- task 级 win / tie / loss。
- bootstrap 95% confidence interval。
- 不同 context length 下的 degradation slope。
- 按 noise type、difficulty 和 failure type 分层的结果。

API 模型仍可能具有非确定性。Pilot 阶段每个配置至少运行 2 次，主实验建议至少 3 次。
差异很小时优先增加重复次数和任务数量，不只报告单次点估计。

### 10.3 数据隔离

- `dev`：开发 Context Policy 和 prompt。
- `validation`：选择阈值、Top-K、预算和 summary schema。
- `test`：冻结后只运行最终对比。
- external validation 与内部 benchmark repository 隔离。
- test 轨迹、hidden tests 和 reference patches 不得写入长期 Memory。

## 11. 当前仓库落点

保持本仓库现有结构，新增模块建议如下：

```text
harness/
  context/
    models.py          # ContextEvent、ContextItem、ContextBundle
    manager.py         # ContextManager 统一入口
    budget.py          # token budget 计算与分配
    policies.py        # full、window、pruning、structured 等策略
    compaction.py      # summary 与 lineage
    retrieval.py       # history / artifact / memory retrieval
    state.py           # Task State projector
  memory/
    schemas.py         # MemoryRecord
    store.py           # 本地可复现 store
    writer.py          # write / update policy
    retriever.py       # ranking 与 conflict filtering
  agents/
    ...                # 复用现有 adapter，接入 ContextManager

tasks/benchmarks/
  context_unit/        # Context Pipeline 单元评测数据
  contextual_coding/   # 成对上下文 Coding tasks
  memory/              # 跨 episode Memory tasks

evaluation/
  context/
    metrics.py
    replay_runner.py
    failure_taxonomy.py
    report.py

scripts/
  run_context_benchmark.py
  build_context_variants.py
  analyze_context_benchmark.py
```

现有模块继续承担原职责：

- `harness/task_spec.py`：扩展 Context benchmark metadata，不复制 TaskSpec。
- `harness/episode.py`：管理 workspace、测试、patch、reward 和 episode 输出。
- `harness/agents/mini_swe_agent.py`：保留 mini-swe-agent adapter 边界。
- `tasks/benchmarks/trace/`：保留现有 failure phenotype 的离线 Python 复现。
- `scripts/run_local_benchmark.py`：继续作为普通 coding baseline runner。

Context 和 Memory 逻辑不写入 `external/mini-swe-agent` submodule，除非后续证明存在通用接口缺口。

## 12. 轨迹与可复现性

每次模型调用除现有 trajectory 外，还需记录：

```json
{
  "step": 12,
  "context_policy": "structured_state_v1",
  "token_budget": 32000,
  "candidate_item_ids": [],
  "selected_item_ids": [],
  "dropped_items": [{"id": "event_7", "reason": "old_success_output"}],
  "partitions": {
    "pinned": {"tokens": 900},
    "task_state": {"tokens": 1200},
    "memory": {"tokens": 1800},
    "recent_history": {"tokens": 6000},
    "tool_observation": {"tokens": 2500}
  },
  "retrieval": {
    "query": "...",
    "candidate_scores": [],
    "selected_memory_ids": []
  },
  "compaction": {
    "summary_id": null,
    "source_event_ids": []
  },
  "model_request": {},
  "model_response": {},
  "usage": {},
  "latency_ms": 0
}
```

原始大文件、代码和工具日志可存为 artifact，但 trajectory 中必须保留稳定 ID、hash 和路径，
以便重放时得到相同输入。

## 13. 分阶段实施计划

### V0：冻结实验协议

实现内容：

- `ContextEvent`、`ContextBundle`、`TaskState` schema。
- Context Policy 接口。
- 每步 Context provenance 和 API usage 记录。
- GPT-5.6 Responses API model adapter 的实验配置。

验收标准：同一条已有 trajectory 可以确定性重建每一步候选 Context，并输出 token 分区报告。

### V1：Context Baseline

实现：

- Full History。
- Sliding Window。
- Tool Output Pruning。

先使用现有 28 个本地任务完成 runner 校准。每个任务运行 2-3 次，估计成功率波动、成本和
失败分布；该结果只作为基础能力校准，不作为 Context Manager 的最终结论。

验收标准：三种策略能在相同任务配置下运行，且每一步的实际 Context 可审计、可重放。

### V2：Context Unit Eval

构建首批 100 条人工审阅样本，再扩展到 200-500 条。优先覆盖：

- constraint retention。
- active task detection。
- stale / conflict resolution。
- critical event selection。
- summary fidelity。

验收标准：所有 gold label 有明确 source event，规则指标能够自动计算。

### V3：Structured State 与 Summary

实现：

- Structured Task State projector。
- Structured Summary。
- Summary + recent history policy。
- Structured State + recent history policy。

验收标准：State 和 Summary 的 fact precision / recall 可以独立评测；任何状态都可以追溯到
原始 event。

### V4：Contextual Coding Pilot

建议首轮矩阵：

```text
12 tasks
x 3 policies: full / pruning / structured
x 3 lengths: 8K / 64K / 256K
x 2 repeats
= 216 episodes
```

验收标准：能够产出 paired task 结果、pipeline failure attribution 和 quality-cost 图表，并据此
淘汰明显较弱的策略。

### V5：Long-term Memory

实现：

- 本地 Memory Store。
- rule-based write policy。
- task/state-aware retrieval query。
- semantic + recency + importance ranking。
- update、conflict 和 stale 生命周期。

Embedding 初期可以使用可复现的本地模型或 API，但必须将 embedding backend 作为独立变量。
第一轮也应保留 BM25 / lexical baseline，避免把向量检索当作默认正确答案。

验收标准：Storage、Retrieval、Utilization 和 Task Outcome 四层指标均可独立计算。

### V6：主实验与消融

扩大至 30-50 个 contextual coding tasks，每个最终配置至少运行 3 次。消融项包括：

- 移除 Task State。
- 移除 Summary。
- 移除 recency / importance。
- Top-K 为 1 / 3 / 5 / 10。
- 不同 token budget。
- user-only query 与 task-state-aware query。

验收标准：完成冻结 test split 的 paired evaluation，并报告置信区间和 Pareto frontier。

### V7：Agentic Memory 与 API 原生能力对照

比较：

- 自动 Memory retrieval。
- Memory as Tool。
- OpenAI persisted reasoning。
- OpenAI 原生 compaction。
- 自研 Context Manager 与原生能力组合。

验收标准：能够区分 Harness Context Policy、模型 reasoning state 和 Agent 自主 Memory action
各自带来的收益与成本。

### V8：External Validation 与后续 RL

在外部 Python coding tasks 上验证泛化。只有在 heuristic 和 LLM policy baseline 稳定后，才研究：

```text
reward = task_success - lambda * token_cost - policy_penalties
```

RL 的研究对象可以是 Context selection、Memory write、retrieval 或 compression policy，不能在
缺少 pipeline 标注和可靠 baseline 时直接联合训练。

## 14. 首个可交付里程碑

首个里程碑应控制在一个小而完整的闭环：

1. 定义 Context schema 和 Policy 接口。
2. 实现 Full History、Sliding Window、Tool Output Pruning。
3. 扩展 trajectory，记录实际 Context、token 分区和选择 provenance。
4. 建立 30-50 条 Context Unit Eval。
5. 从现有本地任务选 6 个，生成 `clean / stale_state / critical_middle` variants。
6. 使用固定 GPT-5.6 Terra 配置跑小规模 paired pilot。
7. 输出 solve、constraint retention、critical event recall、token、cost 和 latency 报告。

完成该里程碑后，再决定 Structured Summary、Task State 和 Long-term Memory 的具体实现，
以实验暴露的问题驱动下一阶段，而不是预先建设复杂 Memory 平台。

## 15. 项目最终应回答的问题

项目完成后，应能用实验而不是概念回答：

- 为什么完整历史可能比精简上下文更差？
- Summary 在什么任务和长度下开始丢失关键事实？
- Conversation Memory 与 Structured Task State 的职责如何区分？
- 哪些信息值得跨 episode 写入 Memory？
- 检索成功为什么不等于利用成功？
- 如何识别并淘汰 stale 或 conflicting Memory？
- 自动 retrieval 与 Memory as Tool 各自适合什么任务？
- 在固定 token budget 下，Context 应如何分配？
- Context Pipeline 的失败如何与模型推理、工具执行失败区分？
- Context Policy 的质量提升是否足以覆盖额外延迟和成本？

最终产物不是一个“会记忆的 Agent”演示，而是一套可以复现、比较和解释 Context Strategy
对 Coding Agent 长期任务表现影响的研究系统。
