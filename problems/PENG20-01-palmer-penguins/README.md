# PENG20-01 · Palmer Penguins 教学基准改编

用途：商业课程兼历史练习，面向初中入门；公开历史数据，不能作为秘密答案的新盲榜。

- 任务：用喙长、喙深、鳍肢长和体重预测三种企鹅。
- **当前v2切分：训练308条、A榜17条、B榜17条，三者互不重叠。**
- 比例：90%/5%/5%，342条按最大余数取整；实际90.0585%/4.9708%/4.9708%。
- 指标：A/B各自三类宏平均F1；参数选择只用训练内部5折分层交叉验证。
- Baseline A/B：**0.1944444444 / 0.2133333333**。
- Ref A/B：**1.0000000000 / 1.0000000000**。
- 验证：两份Notebook×local／DATA_PATH挂载四次完整执行；**39/39**评分案例通过，含A/B独立性测试。
- 权利：上游数据包CC0，保留原始观测引用；未用原插画；按用户要求GitHub公有，成品未指定开源许可证。

## 原创赛事封面

[中文版封面](delivery/v2/palmer_penguins_task/fig/cover_zh_1920x1080.png)／[英文版封面](delivery/v2/palmer_penguins_task/fig/cover_en_1920x1080.png)，均1920×1080、16:9 PNG且≤5 MB；不使用原作者插画。

## 当前资料

- [方案确认记录](delivery/v2/方案确认记录.md)
- [落地报告v2](delivery/v2/落地报告_v2.md)
- [上线预填表](delivery/v2/上线预填表_Palmer%20Penguins企鹅体形分类.md)：待确认项均加粗；上传平台之前与东奕汐对齐。
- [本地交接表预填稿](delivery/v2/题包交接表_本地预填.md)
- [中文题面](delivery/v2/palmer_penguins_task/problem.md)／[英文题面](delivery/v2/palmer_penguins_task/problem_en.md)
- [选手包](delivery/v2/palmer_penguins_player_v2.zip)
- [教师完整交付包](delivery/v2/palmer_penguins_internal_v2.zip)：含答案、Ref和测试证据，按用户要求公开。
- [来源和原始观测项目引用](delivery/v2/palmer_penguins_task/provenance/SOURCES.md)
- [原始诊断与历史方案](planning/)：供追溯，当前以v2确认记录为准。

## A/B契约

A为`test/val.csv`，B为`test/test.csv`，各17条不同记录。`submission.zip`根目录包含
`submission_val.csv`和`submission_test.csv`，每份各17行`sample_id,species`。
评分字段`public_a`只算A，`private_b`只算B，**不再使用镜像分数**。
两榜恰好同分也不表示样本相同，数据独立性由源行、ID和四测量组合无交集以及评分测试验证。

每榜只有17条，小分差波动明显，仅用于教学练习。A/B标签仍可从公开源表恢复，不宣称互联网保密。

## 复现与版本

依赖和命令见[教师README](delivery/v2/palmer_penguins_task/README_delivery.md)。
`tools/build.py`使用随附源快照固定种子重建；`tools/verify.py --output-dir 新空目录`复跑两份解及评分测试。
`tools/finalize.py`依据本次实际结果更新文档、交付ZIP及哈希。

本地只维护delivery/v2。旧273/69及镜像方案已撤销，旧题包由Git历史追溯，不额外复制归档。
平台、组织、资源／扣费项目、镜像、真实挂载、权限、赛程与试交仍待确认，未进行比赛平台上线。

本轮SOP复核及遗漏补齐结果见[逐项复核报告](delivery/v2/SOP逐项复核报告_Palmer%20Penguins企鹅体形分类.md)，平台可粘贴素材见[中英文基础配置文案](delivery/v2/上线基础配置文案_Palmer%20Penguins企鹅体形分类.md)。
