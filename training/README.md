# Training

SFT / RL 数据处理与训练入口。

第一阶段重点：

- 从成功 episode 导出 SFT messages。
- 过滤失败、格式错误和高风险轨迹。
- 保留失败样本用于错误分析。
- 准备 Qwen Coder / Qwen3.5 系列训练配置。

RL 在评测闭环和 SFT 数据稳定后再进入。
