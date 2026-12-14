# PENG20-01 · Palmer Penguins 教学基准改编

用途：商业课程兼历史练习；初中入门。数据来自公开历史观测，无法作为秘密答案的新盲榜。

- 任务：用喙长、喙深、鳍肢长和体重预测三种企鹅。
- 数据：原始344条，去除四项测量全部缺失的2条；273条训练、69条单测试集。
- 评价：三类宏平均F1；训练集内部5折分层交叉验证。
- 本地成绩：多数类Baseline **0.2020202020**，逻辑回归参考解 **1.0000000000**。
- 测试：两份Notebook × local／DATA_PATH挂载两种入口；30项评分测试通过。
- 权利：上游数据包CC0，保留来源和原始观测项目引用；未用原插画；当前按用户要求公开托管，成品未指定开源许可。

## 当前有效资料

- [方案确认记录](delivery/v1/方案确认记录.md)：当前273／69方案的依据。
- [落地报告](delivery/v1/落地报告_v1.md)：文件、方法、成绩、资源及测试结果。
- [上线预填表](delivery/v1/上线预填表.md)：上传之前与东奕汐对齐；未确定字段标待确认。
- [本地交接表预填稿](delivery/v1/题包交接表_本地预填.md)：尚非第3步最终交付或线上验收凭证。
- [中文题面](delivery/v1/palmer_penguins_task/problem.md)／[英文题面](delivery/v1/palmer_penguins_task/problem_en.md)。
- [选手包](delivery/v1/palmer_penguins_player_v1.zip)：不含答案和参考解。
- [教师完整交付ZIP](delivery/v1/palmer_penguins_internal_v1.zip)：含答案、参考解和验证证据；按本次公开托管要求一并发布。
- [原题诊断与历史方案](planning/)：v1—v4保留供追溯，其中240／51／51等旧建议未实施。
- [来源与原始观测引用](delivery/v1/palmer_penguins_task/provenance/SOURCES.md)。

## 单榜与平台字段

只有一个69条测试集，没有独立A/B数据。SOP兼容JSON的public_a与private_b返回同一测试集成绩，
private_b仅为字段镜像；不表示两个独立榜。平台须核实单榜配置，当前未上线。

## 复现

依赖及命令见[教师README](delivery/v1/palmer_penguins_task/README_delivery.md)。
在delivery/v1下，tools/verify.py支持--output-dir指定新的空结果目录，不覆盖既有验证证据。
build.py优先使用随附teacher/source_snapshot，源数据与切分均可离线复现。
验证记录保留原始Windows路径作为历史证据；代码依据自身路径定位题包，不依赖这些记录路径。
