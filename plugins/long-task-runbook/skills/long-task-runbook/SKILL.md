---
name: long-task-runbook
description: Plan, execute, resume, or independently review multi-stage work across sessions and handoffs. Use when a fresh agent must identify the assigned task and working copy, verify prior results, and continue to an agreed stopping point.
---

# 长程任务

单次能完成的小改动直接做并验证，无需另建台账。

| 本轮请求 | 读 |
| --- | --- |
| 规划、拆包或指派 | [任务拆分与指派](references/task-packets.md) |
| 执行、续跑或换人接手 | [从检查点恢复](references/recovery-and-review.md#从检查点恢复) |
| 审查、返修或验收 | [复核和验收](references/recovery-and-review.md#复核和验收) |

当前用户指派决定范围与停止点；工作副本与原始回执决定实际状态。计划、旧检查点、验证通过均不授权新的操作，包括提交、推送和发布。

连续完成已授权且依赖满足的工作；局部受阻时继续不受影响的部分。需要交接时更新原检查点，没有再用[短接棒单](references/handoff.md)。只读任务在回复里交回，不写文件。
