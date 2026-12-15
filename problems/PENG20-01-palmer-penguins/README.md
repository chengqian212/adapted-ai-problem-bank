# PENG20-01 · Palmer Penguins 教学基准

商业课程兼历史练习，面向初中入门。308条训练、A榜17条、B榜17条，三组独立；A/B分别以三类宏平均F1评分。

## 从这里找文件

| 目录 | 内容与用途 |
|---|---|
| [题包](题包/) | 最终标准题包：中英文题面、Baseline、训练和双榜输入、评分器、答案及封面。含评分答案，不能整体发给选手。 |
| [上传包](上传包/) | 平台用train／test／metrics三个ZIP、选手练习ZIP和完整交接ZIP。 |
| [报告](报告/) | 上线预填表、交接表、落地报告、SOP复核与原题诊断。 |
| [教师材料](教师材料/) | 参考解、划分映射、原始快照、方法对照与消融分析。 |
| [验证记录](验证记录/) | Notebook执行记录、实际预测、评分结果、环境与异常提交案例。 |
| [工具](工具/) | 制数、比较、验证、报告和打包脚本。 |

## 常用入口

- [上线预填表](报告/上线预填表_Palmer%20Penguins企鹅体形分类.md)：上传前与东奕汐对齐，未确定的值加粗标注。
- [题包交接表](报告/题包交接表_本地预填.md)／[落地报告](报告/落地报告_v2.md)。
- [SOP逐项复核](报告/SOP逐项复核报告_Palmer%20Penguins企鹅体形分类.md)／[中英文上线文案](报告/上线基础配置文案_Palmer%20Penguins企鹅体形分类.md)。
- [中文题面](题包/problem.md)／[英文题面](题包/problem_en.md)。
- [选手练习包](上传包/palmer_penguins_player_v2.zip)：不含评分答案和参考解。
- [完整交接包](上传包/palmer_penguins_internal_v2.zip)：含教师材料及验证记录，不发给选手。
- [中文封面](题包/fig/cover_zh_1920x1080.png)／[英文封面](题包/fig/cover_en_1920x1080.png)：原创1920×1080、16:9 PNG，各小于5 MB。
- [目录整理说明](报告/目录整理说明.md)。

## 上传哪些文件

平台资源分别使用`上传包/palmer_penguins_train_v2.zip`、`palmer_penguins_test_v2.zip`、`palmer_penguins_metrics_v2.zip`。
选手代码提交为`submission.ipynb`，运行后生成`submission.zip`，内部是`submission_val.csv`和`submission_test.csv`。
项目文件版本仍为v2，目录版本由Git管理，不保留delivery/v2或额外归档副本。

## 复跑

从本题目录执行：

```sh
python -m pip install -r 题包/requirements.txt -r 工具/requirements-test.txt
python 工具/sop_audit.py
```

`工具/build.py`从固定快照重建；`工具/verify.py --output-dir 新空目录`运行两份解与评分案例；`工具/finalize.py`更新报告、ZIP及哈希。
详见[运行说明](题包/README_delivery.md)。

Baseline A/B为0.1944444444／0.2133333333，Ref为1／1；固定种子20261214，调参仅用训练内部五折。
原始数据CC0，保留[观测项目与来源引用](题包/provenance/SOURCES.md)；不用原作者插画，成品未指定开源许可证。
本仓库按用户要求公开，历史标签可获取，不作为秘密答案的新盲榜。平台、组织、项目、权限、费用及真实试交尚未确认，未进行平台上线。
