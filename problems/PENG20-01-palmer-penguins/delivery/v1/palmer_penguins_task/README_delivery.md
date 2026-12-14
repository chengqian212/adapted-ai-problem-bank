# Palmer Penguins 本地标准题包 v1（教师目录）

PENG20-01；商业课程兼历史练习；内部交付；2026-12-14。
训练273条、单测试集69条。主指标三类宏平均F1。源数据公开，不能作为新盲榜。
新编题面和代码未指定开源许可，不添加成品LICENSE。
`provenance/DATA_CC0_1.0.txt`只适用于上游数据，不改变成品的交付状态。

## 文件与权限

- `problem.md` / `problem_en.md`：中英文题面。
- `baseline.ipynb`：给学生的多数类Baseline，源Notebook无运行输出。
- `train/train.csv`：273条带标签训练记录。
- `test/test.csv`：69条输入；`sample_submission.csv`是全Adelie格式示例。
- `metrics/metrics.py`、`test_labels.csv`：仅给独立评分作业，不给选手。
- `requirements.txt`：已实测的预测依赖版本；评分器只需Python标准库。
- `contract.json`：教师文件与评分契约。
- `provenance/`：数据许可、来源哈希与观测项目引用。
- 参考解另存于交付根目录的`teacher/refresult.ipynb`，不进入选手包。

本目录是教师标准题包，不应整体公开。向学生分发交付根目录中的`palmer_penguins_player_v1.zip`。
评分资源与参考解须单独保管；线上评分目录的只读、不可见权限仍需平台实际验证。

## 执行与评分

在只包含train/及允许的test/输入的干净选手目录中，把要运行的Notebook复制为submission.ipynb。
安装requirements.txt及教师tools/requirements-test.txt中的Notebook执行依赖后运行：

```powershell
python -m nbconvert --to notebook --execute submission.ipynb --ExecutePreprocessor.kernel_name=python3 --ExecutePreprocessor.timeout=180 --output executed.ipynb
```

默认测试路径为`./test`。挂载入口使用环境变量`DATA_PATH`，其目录根须含`test.csv`。
训练数据目前从`./train/train.csv`读取；线上实际训练挂载路径尚未确定，必须在上线前适配并复测。
程序生成ZIP根只有`submission.csv`的`submission.zip`。
把新ZIP复制到独立评分目录（只有metrics.py和test_labels.csv），运行：

```powershell
python metrics.py
```

成功写出score.json并退出0；无效提交写status=false、数值分数字段为0、退出1。
`public_a`为单测试集MacroF1，`private_b`是相同成绩的接口镜像，**不是独立B榜**。
目标平台及单榜配置未验证，禁止据此声称已有两榜线上验收。

## 实测与复跑

Baseline：0.2020202020；Ref：1.0000000000。
两份Notebook各在local/mounted入口从头执行，两种入口生成字节一致的submission.zip；重复评分一致。
30/30项评分测试通过，含手算样例和独立sklearn指标对照。
Notebook进程树采样峰值最高244.53 MiB；含内核启动最长24.30秒；
评分最长0.185秒。Windows本地结果不代表目标平台性能。

交付根目录`tools/verify.py --output-dir 新结果目录`可在新结果目录复跑SOP全链路；
结果目录必须为空，不覆盖本次证据。
`tools/build.py`从teacher/source_snapshot中的已核查快照构建数据，仅用于教师复现；
`tools/compare.py`记录训练集内CV与固定测试对照，不能用于按测试分数反复选方案。
详细环境、命令、资源、执行Notebook、预测和score.json见交付根目录`验证记录/`。

原始数据未提供官方比赛切分、指标或Notebook。本题原创定义了文件契约和评分，
未更改标签或制造额外真实观测。去除原始行号、打乱、改ID并不让公开标签保密。
