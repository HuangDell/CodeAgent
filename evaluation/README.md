# Evaluation

评测 runner 和指标汇总目录。

评测指标包括：

- solve rate。
- public / hidden test pass rate。
- 平均 step 数。
- 平均 token / cost / wall time。
- tool format error rate。
- timeout rate。
- patch size。
- 无关文件修改比例。

评测需要支持本地私有任务集，并逐步兼容 SWE-bench 风格任务。

## 本地 benchmark 结果分析

运行 benchmark 后，可以离线分析 `episodes.jsonl` 和每个 episode 的 raw trajectory：

```bash
./.venv/bin/python scripts/analyze_local_benchmark.py outputs/local_benchmark/<run-id>
```

默认输出到 `outputs/local_benchmark/<run-id>/analysis/`：

- `report.md`：topline、预算/停止条件诊断、按任务汇总。
- `task_analysis.csv`：per-task 指标，便于排序和筛选。
- `failure_taxonomy_template.jsonl`：人工标注失败主因的模板。
