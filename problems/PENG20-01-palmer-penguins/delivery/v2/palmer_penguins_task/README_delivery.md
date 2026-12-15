# Palmer Penguins教师标准题包 v2

PENG20-01；商业课程兼历史练习；用户授权GitHub公开；成品未指定开源许可。
三组独立数据：train 308、A/val 17、B/test 17。旧单测试集及字段镜像方案已撤销。

## 文件与分发

训练train/train.csv带species；test/val.csv与test/test.csv无species，各有sample_submission_*.csv格式样例。
metrics根为metrics.py、val_labels.csv、test_labels.csv，仅挂评分作业；不挂选手程序。
Baseline位于本目录，Ref另存teacher/refresult.ipynb。源Notebook无输出，不读取评分标签或完整源表。
参考解、源行映射、比较预测及评分答案不进入player ZIP；当前GitHub为公开历史练习，不能宣称这些答案互联网保密。
上游CC0及观测引用见provenance/，成品不新增LICENSE。没有原插画或预训练权重。

## 执行

把Notebook复制为干净选手目录submission.ipynb，只提供train及无标签test。依赖见requirements.txt和tools/requirements-test.txt。

```sh
python -m nbconvert --to notebook --execute submission.ipynb --ExecutePreprocessor.kernel_name=python3 --ExecutePreprocessor.timeout=180 --output executed.ipynb
```

训练从./train/train.csv读取；测试从DATA_PATH或./test读取val.csv与test.csv。真实线上训练挂载待确认，需写回并复测。
唯一产物submission.zip根目录两个CSV：submission_val.csv（A17行）、submission_test.csv（B17行），表头sample_id,species。
独立评分目录放metrics.py、val_labels.csv、test_labels.csv和本次新ZIP，执行python metrics.py。
输出score.json，public_a独立算A，private_b独立算B；无镜像。无效文件或ID使整个提交失败，status=false且退出1。

## 本地结果与复跑

Baseline A/B=0.1944444444/0.2133333333；Ref A/B=1.0000000000/1.0000000000。
四次真实内核执行（两份解×local/mounted），每份解两入口ZIP一致，重复评分一致。
39/39项评分案例通过，含只改A/B另一榜不变、跨榜ID、调换文件及旧单CSV格式拒绝。
Notebook总耗时最长26.532秒，进程树采样峰值245.22 MiB；评分最长0.127秒。Windows本地实测不等于线上资源承诺。
建议预测CPU 2核2GiB180秒，评分CPU 1核256MiB30秒；实际机型与镜像待确认。

从交付根运行tools/verify.py --output-dir 新空目录可重验；不要覆盖既有记录。
tools/build.py使用teacher/source_snapshot固定快照离线重建，tools/compare.py只按训练CV调参后分别评A/B。
tools/finalize.py从实际结果生成报告和包。测试证据在验证记录/，不重复保存工作区副本。

## 原创封面

中英文赛事封面已补齐，均为1920×1080、16:9 PNG且各≤5 MB。文件位于palmer_penguins_task/fig/（从题包目录看为fig/），中文cover_zh_1920x1080.png，英文cover_en_1920x1080.png；提示词及检查记录同目录保存。未使用原作者插画。

## 本地安装与复跑入口

以下命令从交付根目录`delivery/v2`执行，而不是从`palmer_penguins_task/`子目录执行：

```sh
python -m pip install -r palmer_penguins_task/requirements.txt -r tools/requirements-test.txt
python tools/sop_audit.py
```

安装命令用于准备新的Python环境；现有环境已满足依赖时无需重复安装。模型依赖与Notebook运行工具的两个清单路径均已写全。SOP复核从实际发布ZIP读取输入与代码，自动使用临时目录复跑两份解的两种入口、仅训练集预览及评分测试；完成后删除临时输入副本，输出`验证记录/SOP复核结果.json`，默认不覆盖原始正式验证记录。

Baseline只挂训练集时可先运行读取数据和训练模型单元；最后的推理单元必须有`DATA_PATH`或本地`test/`，缺少A/B输入时会明确报错，不生成伪造提交。
