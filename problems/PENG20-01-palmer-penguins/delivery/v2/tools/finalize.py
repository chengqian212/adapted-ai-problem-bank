"""Generate current independent-A/B reports, SOP prefill, packages and content hashes."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

import nbformat
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
TASK=ROOT/'palmer_penguins_task'
TEACHER=ROOT/'teacher'
RECORDS=ROOT/'验证记录'
FEATURES=['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']
CLASSES=['Adelie','Chinstrap','Gentoo']


def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(text.strip()+'\n',encoding='utf8')


def load(path): return json.loads(path.read_text(encoding='utf8'))


def dump(path,value): write(path,json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False))


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def fixed_ablation_section():
    """Render completed fixed-parameter diagnostics, rejecting stale input evidence."""
    problem=ROOT.parents[1]
    evidence=problem/'analysis/固定参数消融/results.json'
    bundled=False
    if not evidence.is_file():
        evidence=ROOT/'analysis/固定参数消融/results.json'
        bundled=True
    if not evidence.is_file():
        return ''
    data=load(evidence)
    assert data['split']=={'train':308,'A':17,'B':17}
    params=data['fixed_classifier_parameters']
    assert params['C']==100 and params['max_iter']==2000 and params['random_state']==20261214
    for name,expected in data['input_sha256'].items():
        input_path=(ROOT/Path(name).relative_to('delivery/v2')) if bundled else (problem/name)
        if sha(input_path)!=expected:
            compatibility=load(evidence.parent/'input_compatibility.json')
            assert input_path.name=='refresult.ipynb'
            assert expected==compatibility['historical_ref_sha256']
            assert sha(input_path)==compatibility['current_ref_sha256']
            model=nbformat.read(input_path,as_version=4).cells[2].source
            assert hashlib.sha256(model.encode()).hexdigest()==compatibility['unchanged_model_cell_sha256']
    entries=data['results']
    expected=['full','no_scaling']+['drop_'+feature for feature in FEATURES]
    assert [entry['name'] for entry in entries]==expected
    rows='\n'.join(
        f"| {entry['label']} | {entry['cv_mean']:.6f} ± {entry['cv_std']:.6f} | "
        f"{entry['boards']['val']['macro_f1']:.6f} | {entry['boards']['test']['macro_f1']:.6f} | "
        f"{entry['boards']['val']['errors']}／{entry['boards']['test']['errors']} |"
        for entry in entries)
    fits=[entry['final_fit'] for entry in entries]+[fold['fit'] for entry in entries for fold in entry['cv_folds']]
    assert len(fits)==36 and not any(fit['convergence_warnings'] for fit in fits)
    return f'''### 7.2 固定划分与参数的消融实验（2026-12-15补充）

与7.1各方法分别调参的对照不同，本组严格固定当前308训练／A17／B17和参考解参数：
`C=100`、`max_iter=2000`、`random_state=20261214`、`solver=lbfgs`、`penalty=l2`、`tol=0.0001`，其余默认值一致。
完整Ref为对照；另做去掉标准化及分别去掉喙长、喙深、鳍肢长、体重，共六组。
去掉特征的四组仍标准化剩余特征。所有条件重用相同训练内部五折，标准化逐折拟合，不重新搜索参数，不使用A/B标签调参。

| 条件 | 训练CV平均MacroF1 ± 标准差 | A MacroF1 | B MacroF1 | A／B错误条数 |
|---|---:|---:|---:|---|
{rows}

六组各五次CV拟合加一次308条最终拟合，共36次，均无收敛警告；完整对照复现正式Ref的CV均值和两榜分数。

- **去掉喙长下降最明显**：CV由0.9920降至0.7481；A错2条、B错4条，F1分别为0.8472、0.6944。当前模型配置下，喙长包含其他三项不能完全替代的信息。
- **去掉喙深也有下降**：CV降至0.9671，A错1条、F1降至0.9373；B仍满分，不能据此断言喙深无用。
- **去掉标准化、鳍肢长或体重，A/B仍满分，CV均值则分别降至0.9814、0.9879、0.9811**。各17条的小榜没有体现所有差异，满分并列不等于相应因素没有作用。
- 这是固定模型与划分下的条件性对照，不是通用特征重要性排名或因果结论。去掉标准化会同时改变固定C对应的原始单位尺度下正则行为，不能将结果泛化到重新调参后的最佳模型。
- C沿用此前训练CV选出的值，因此本次CV用于比较配置，不是新的独立无偏泛化估计；折间标准差不是置信区间。不根据这些结果换种子、改正式Ref或挑选测试样本。

实验脚本、逐折ID、逐条预测、混淆矩阵、输入哈希及收敛记录见
[完整实验报告](../../analysis/固定参数消融/实验报告.md)、
[results.json](../../analysis/固定参数消融/results.json)、
[复现脚本](../../analysis/固定参数消融/run_ablation.py)。教师完整ZIP的`analysis/固定参数消融/`也附有同一份证据，脚本以完整仓库布局复现。正式划分、模型、评分器和原有A/B成绩均未改变。后续SOP复核仅调整Notebook读取A/B的时机，模型单元一致性见input_compatibility.json，原实验输入哈希继续保留。
'''


def archive(path,entries):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for name,p in sorted(entries): z.write(p,arcname=name)


def problem_documents():
    write(TASK/'problem.md',r'''
## 企鹅体形分类：三种企鹅的测量练习

### 一、题目概述

研究者测量企鹅的喙、鳍肢和体重，比较物种之间的体形差异。Palmer Penguins来自南极Palmer Station长期生态研究项目，由Kristen Gorman博士及项目团队采集并公开。

本题使用公开历史数据练习分类，面向初中入门课程。原始物种标签已公开，本题适用于商业课程和历史练习，不作为秘密答案的选拔考试。请通过训练模型、比较训练集内部验证结果和分析误判完成学习。

### 二、数据集

源表344条，排除四项体形测量全部缺失的2条后，使用342条。按物种分层随机划分为训练集、A榜与B榜，三者没有重复记录。

| 部分 | 目标比例 | 实际条数 | 实际比例 | 文件 |
|---|---:|---:|---:|---|
| 训练集 | 90% | 308 | 90.0585% | `train/train.csv`，带species |
| A榜 | 5% | 17 | 4.9708% | `test/val.csv`，不带species |
| B榜 | 5% | 17 | 4.9708% | `test/test.csv`，不带species |

342的5%是17.1条，因此按最大余数方法分配整数样本为308/17/17。A/B是真正不同的两组记录，分别计分，不相互镜像或合并。

| 字段 | 含义 | 单位／取值 |
|---|---|---|
| `sample_id` | 对齐预测的样本编号，不是学习特征 | 字符串 |
| `bill_length_mm` | 喙长 | 毫米 |
| `bill_depth_mm` | 喙深 | 毫米 |
| `flipper_length_mm` | 鳍肢长 | 毫米 |
| `body_mass_g` | 体重 | 克 |
| `species` | 物种，仅训练表提供 | `Adelie`、`Chinstrap`、`Gentoo` |

四项输入均完整；不使用岛屿、性别、年份或源行号。喙长和喙深描述喙的两个尺寸，鳍肢长描述企鹅由翅膀演化而来的鳍肢长度；同物种之间也有个体差异。

测试目录还有`sample_submission_val.csv`与`sample_submission_test.csv`，各17条，全部填Adelie用于演示格式，不是真实答案。训练数据请在比赛详情页的「数据集」标签页查看；测试输入由评测环境挂载。来源与原始观测项目引用见`provenance/SOURCES.md`。

### 三、任务

分别为A榜和B榜每条输入预测一个物种。模型只根据308条训练记录学习，建议在训练集内部做5折分层交叉验证：每次用其中四折训练、一折验证，轮换五次，保持各物种比例。需要学习参数的预处理（如标准化）也只能用当次训练折拟合。

A榜用于过程反馈，B榜用于最终评价，具体展示时间以赛事规则为准。教师参考解只用训练内部交叉验证选参数，不用A/B标签调参。

### 四、提交

上传`submission.ipynb`。Notebook在工作目录生成`submission.zip`，ZIP根目录恰好包含：

| 文件 | 对应榜单 | 行数 | 表头顺序 |
|---|---|---:|---|
| `submission_val.csv` | A | 17 | `sample_id,species` |
| `submission_test.csv` | B | 17 | `sample_id,species` |

每份CSV必须恰好覆盖该榜全部ID一次，行序不限；不能用另一榜ID代替，不能缺行、重复、增加ID或提交空标签／概率。标签大小写固定。CSV为UTF-8，ZIP≤128 KiB，每份解压后CSV≤64 KiB；只接受普通文件与stored／deflate压缩，不接受加密、目录或额外成员。

A榜格式示例（标签只演示格式）：

```csv
sample_id,species
val_0001,Adelie
val_0002,Chinstrap
```

B榜使用`test_`编号和相同表头。完整读取与打包示例见赛事详情页顶部「Baseline」标签页。

### 五、评分

A/B分别计算三类宏平均F1，范围0—1，越大越好，同分并列。两榜不合并、加权或共享成绩。

对每个物种，TP为正确预测该类的数量，FP为其他类误判成该类的数量，FN为该类被错判的数量：

`F1 = 2 × TP / (2 × TP + FP + FN)`

分母为0时记0。`MacroF1 = (F1_Adelie + F1_Chinstrap + F1_Gentoo) / 3`。

例如三类各一条，全猜Adelie时该类F1为0.5，其他为0，宏平均约0.1667。三类等权，避免只预测多数类也得到较高评价。

任一榜文件或ID不合法，整个提交无效并返回原因，不自动修补或丢行。每榜只有17条，改变一条预测会使该榜辅助准确率改变约5.88个百分点，宏平均F1变化还取决于类别；小分差不代表稳定能力排序。
''')
    write(TASK/'problem_en.md',r'''
## Penguin Body Measurements: A Three-Species Classification Exercise

### Problem Description

Dr. Kristen Gorman and the Palmer Station Long Term Ecological Research program collected and released penguin measurements in Antarctica. This introductory exercise uses those public historical observations to learn species classification. It is intended for commercial courses and historical practice, not selection with secret answers; the original labels are public.

### Dataset

Two of the 344 source observations have all four measurements missing and are excluded. The remaining 342 observations are randomly split, stratified by species, into three disjoint partitions:

| Partition | Target share | Rows | Actual share | File |
|---|---:|---:|---:|---|
| Training | 90% | 308 | 90.0585% | `train/train.csv`, includes species |
| A board | 5% | 17 | 4.9708% | `test/val.csv`, no species |
| B board | 5% | 17 | 4.9708% | `test/test.csv`, no species |

Five percent of 342 is 17.1; largest-remainder rounding gives 308/17/17. A and B contain different records and are scored independently. Neither score is a mirror of the other.

| Field | Meaning | Unit or values |
|---|---|---|
| `sample_id` | ID for aligning predictions; not a feature | String |
| `bill_length_mm` | Bill length | Millimeters |
| `bill_depth_mm` | Bill depth | Millimeters |
| `flipper_length_mm` | Flipper length | Millimeters |
| `body_mass_g` | Body mass | Grams |
| `species` | Training label | `Adelie`, `Chinstrap`, `Gentoo` |

All four input measurements are complete. Island, sex, year and original row numbers are excluded. Bill length and depth describe two bill dimensions; flipper length measures the penguin's modified wing. Individuals within a species can differ in size.

`test/sample_submission_val.csv` and `test/sample_submission_test.csv` each contain 17 example predictions, all set to Adelie. They illustrate format, not correct answers. Find training data under the competition page's Dataset tab; evaluation supplies the test inputs. Sources and original observation citations are included in `provenance/SOURCES.md`.

### Mission

Predict a species for every record on both boards. Learn from the 308 training records. Five-fold stratified cross-validation within training is recommended: train on four folds and validate on the remaining fold, rotating through all five. Fit preprocessing such as standardization only on each fold's training portion.

A provides progress feedback and B provides final evaluation; the event rules determine visibility. The reference solution selects parameters using training-only cross-validation, without A/B labels.

### Submission

Upload `submission.ipynb`. It must create `submission.zip` in the working directory, containing exactly two regular files at its root:

| File | Board | Rows | Exact header |
|---|---|---:|---|
| `submission_val.csv` | A | 17 | `sample_id,species` |
| `submission_test.csv` | B | 17 | `sample_id,species` |

Each file must cover its own board's IDs exactly once; row order is unrestricted. Missing, repeated, extra or cross-board IDs invalidate the submission. Empty labels, probabilities and other species names are invalid. Labels are case-sensitive. CSVs must be UTF-8; the ZIP limit is 128 KiB and each uncompressed CSV limit is 64 KiB. Only stored or deflate compression is accepted; directories, encrypted files and extra members are rejected.

A-board format example, with illustrative labels:

```csv
sample_id,species
val_0001,Adelie
val_0002,Chinstrap
```

B uses `test_` IDs with the same header. See the Baseline tab for data loading and packaging instructions.

### Score

Each board independently uses macro F1 across the three fixed species, between 0 and 1; higher is better and ties remain tied. Scores are not pooled, weighted together or mirrored.

For a species, TP counts correctly predicted members, FP counts other species predicted as this species, and FN counts members predicted as another species:

`F1 = 2 * TP / (2 * TP + FP + FN)`

A zero denominator gives zero. `MacroF1 = (F1_Adelie + F1_Chinstrap + F1_Gentoo) / 3`.

With one observation of each species, always predicting Adelie gives its F1 as 0.5 and the other two as zero, for macro F1 approximately 0.1667. Equal weighting prevents the largest class dominating the metric.

If either board has invalid format or IDs, the entire submission is invalid with a clear reason; no rows are silently repaired or dropped. Each board has only 17 records: one changed prediction alters its diagnostic accuracy by about 5.88 percentage points, while macro F1 depends on affected classes. Small score differences do not establish stable differences in ability.
''')


def audit():
    frames={n:pd.read_csv(TASK/('train' if n=='train' else 'test')/f'{n}.csv') for n in ['train','val','test']}
    assert [len(frames[n]) for n in frames]==[308,17,17]
    for n,f in frames.items():
        assert f.sample_id.is_unique and not f[FEATURES].isna().any().any()
        if n!='train': assert 'species' not in f
    for i,a in enumerate(frames):
        for b in list(frames)[i+1:]:
            assert set(frames[a].sample_id).isdisjoint(frames[b].sample_id)
            assert set(map(tuple,frames[a][FEATURES].values)).isdisjoint(map(tuple,frames[b][FEATURES].values))
    for path in [TASK/'baseline.ipynb',TEACHER/'refresult.ipynb']:
        nb=nbformat.read(path,as_version=4);nbformat.validate(nb)
        code='\n'.join(c.source for c in nb.cells if c.cell_type=='code')
        assert all(c.execution_count is None and c.outputs==[] for c in nb.cells if c.cell_type=='code')
        assert 'test_labels' not in code and 'val_labels' not in code and 'metrics/' not in code
    for kind,method in [('baseline','majority_baseline'),('reference','reference_logistic')]:
        with zipfile.ZipFile(RECORDS/kind/'local/player/submission.zip') as z:
            assert set(z.namelist())=={'submission_val.csv','submission_test.csv'}
            for board in ['val','test']:
                pred=pd.read_csv(z.open(f'submission_{board}.csv')).sort_values('sample_id').reset_index(drop=True)
                expected=pd.read_csv(TEACHER/f'{method}_{board}_predictions.csv').sort_values('sample_id').reset_index(drop=True)
                pd.testing.assert_frame_equal(pred,expected)
    for cover_name in ['cover_zh_1920x1080.png','cover_en_1920x1080.png']:
        cover=TASK/'fig'/cover_name
        payload=cover.read_bytes()
        assert payload[:8]==b'\x89PNG\r\n\x1a\n'
        assert (int.from_bytes(payload[16:20],'big'),int.from_bytes(payload[20:24],'big'))==(1920,1080)
        assert len(payload)<=5_000_000
    return {'train_A_B_rows':[308,17,17],'IDs_and_measurement_keys_pairwise_disjoint':True,
            'notebooks_valid_and_output_clean':True,'notebooks_do_not_read_labels':True,
            'notebook_predictions_match_comparison':True,'independent_boards':True,'original_covers_1920x1080_16_9_under_5MB':True}


def main():
    problem_documents()
    checks=audit();dump(RECORDS/'delivery_checks.json',checks)
    runs=load(RECORDS/'notebook_runs.json');env=load(RECORDS/'environment.json')
    tests=load(RECORDS/'scorer_tests.json');comparison=load(TEACHER/'method_comparison.json')
    by={(r['solution'],r['mode']):r for r in runs};methods={m['method']:m for m in comparison['methods']}
    worst=max(r['notebook_resource']['wall_seconds'] for r in runs)
    memory=max(r['notebook_resource']['sampled_peak_tree_rss_mib'] for r in runs)
    judge=max(r['scorer_resource']['wall_seconds'] for r in runs)
    def score(kind,key):return by[kind,'local']['score']['score'][key]
    ba,bb=score('baseline','public_a'),score('baseline','private_b')
    ra,rb=score('reference','public_a'),score('reference','private_b')
    prefill=(ROOT/'tools/上线预填表正文.md').read_text(encoding='utf8')
    vals={'@@WORST@@':f'{worst:.3f}','@@MEMORY@@':f'{memory:.2f}','@@JUDGE@@':f'{judge:.3f}',
          '@@BASE_LOCAL@@':f"{by['baseline','local']['notebook_resource']['wall_seconds']:.3f}",
          '@@BASE_MOUNT@@':f"{by['baseline','mounted']['notebook_resource']['wall_seconds']:.3f}",
          '@@REF_LOCAL@@':f"{by['reference','local']['notebook_resource']['wall_seconds']:.3f}",
          '@@REF_MOUNT@@':f"{by['reference','mounted']['notebook_resource']['wall_seconds']:.3f}",
          '@@BASE_A@@':f'{ba:.10f}','@@BASE_B@@':f'{bb:.10f}',
          '@@REF_A@@':f'{ra:.10f}','@@REF_B@@':f'{rb:.10f}','@@TESTS@@':f"{tests['passed']}/{tests['total']}"}
    for old,new in vals.items():prefill=prefill.replace(old,new)
    assert '@@' not in prefill
    prefill=re.sub(r'(?:\*\*)?待确认(?:\*\*)?','**待确认**',prefill)
    write(ROOT/'上线预填表_Palmer Penguins企鹅体形分类.md',prefill)
    write(ROOT/'方案确认记录.md',f'''# PENG20-01 已确认方案（题包v2）

日期：2026-12-14。本记录是当前实施依据，旧版仅在Git历史中保留，不额外保存重复本地题包。

用户最新要求：“不行，不允许，AB榜必须分开，每个各占5%”。这项要求覆盖先前273训练／69单测试集及镜像分数字段方案。

- 有效数据342条，四测量完整；原表344条，排除数据行4和272。
- 90%训练、5%A、5%B，最大余数取整为**308／17／17**；实际90.0585%／4.9708%／4.9708%。
- 三者的源记录、sample_id和四测量组合均互不重叠；A文件val.csv，B文件test.csv。
- 训练内部5折分层CV，固定种子20261214；Ref不根据A/B调参或选择切分。
- 提交submission.zip含submission_val.csv、submission_test.csv，各17行；两榜分别MacroF1，无镜像、合并或加权。
- 商业课程兼历史练习；受众／验收按教学基准；数据CC0保留原观测项目引用；不用原插画，不自行添加成品开源许可证。
- 用户已确认本题新建赛事，不续填既有草稿；草稿ID创建后回填，本轮只更新资料。
- 用户已要求GitHub公有；平台、组织、项目、费用、赛程、分享及线上操作仍待确认，不把GitHub公开视为平台操作授权。

实测Baseline A/B={ba:.10f}/{bb:.10f}，Ref A/B={ra:.10f}/{rb:.10f}。每榜只有17条且答案来自公开历史资料，不用于稳定细粒度选拔。
''')
    write(TASK/'README_delivery.md',f'''# Palmer Penguins教师标准题包 v2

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

Baseline A/B={ba:.10f}/{bb:.10f}；Ref A/B={ra:.10f}/{rb:.10f}。
四次真实内核执行（两份解×local/mounted），每份解两入口ZIP一致，重复评分一致。
{tests['passed']}/{tests['total']}项评分案例通过，含只改A/B另一榜不变、跨榜ID、调换文件及旧单CSV格式拒绝。
Notebook总耗时最长{worst:.3f}秒，进程树采样峰值{memory:.2f} MiB；评分最长{judge:.3f}秒。Windows本地实测不等于线上资源承诺。
建议预测CPU 2核2GiB180秒，评分CPU 1核256MiB30秒；实际机型与镜像待确认。

从交付根运行tools/verify.py --output-dir 新空目录可重验；不要覆盖既有记录。
tools/build.py使用teacher/source_snapshot固定快照离线重建，tools/compare.py只按训练CV调参后分别评A/B。
tools/finalize.py从实际结果生成报告和包。测试证据在验证记录/，不重复保存工作区副本。
''')
    rows='\n'.join(f"| {m['method']} | {m['selection_cv_mean']:.6f} ± {m['selection_cv_std']:.6f} | {m['boards']['val']['macro_f1']:.6f} | {m['boards']['test']['macro_f1']:.6f} | {m['cv_search_and_refit_seconds']:.4f} |" for m in comparison['methods'])
    resources='\n'.join(f"| {r['solution']} | {r['mode']} | {r['notebook_resource']['wall_seconds']:.3f} | {r['notebook_resource']['sampled_peak_tree_rss_mib']:.2f} | {r['scorer_resource']['wall_seconds']:.3f} |" for r in runs)
    ref=methods['reference_logistic'];audit_data=load(TEACHER/'split_audit.json')
    ablation_section=fixed_ablation_section()
    requirements='''| 用户要求或库内约束 | 落实位置 | 状态 |
|---|---|---|
| 查询系列赛候选池第29项Palmer Penguins | planning核查证据及teacher/source_snapshot，关联PENG20-01 | 已落实 |
| 依出题Skill工作流、方案／落地模板和题包交接表 | 原诊断方案；本报告0—7节及附表；预填交接表 | 已落实本地阶段 |
| 先诊断方案，确认后再做题包 | planning及确认记录；用户要求改切分后重建、重跑 | 已落实 |
| 核查任务、数据、原评分、解法及文件缺项／冲突 | planning及本报告2、3、5、6节 | 已落实；上游无官方比赛切分和评分器 |
| 核查题面、代码、数据、图片、权重许可，无证据待确认 | provenance及dependency_license_inventory；未引入原作者插画或预训练权重 | 已落实指定材料范围 |
| 沿用／标准化、缺材料补齐、授权不足替换路线 | 第1步方案；本次原创题面、代码和评分契约 | 已落实 |
| 公开答案区分历史练习与新盲榜，核查泄漏与区分度 | 题面和风险说明；源表四测量可查回标签 | 已落实，仅历史教学 |
| 商业课程和历史练习、受众及验收按教学基准 | 四特征三分类，初中入门；允许合理模型并列 | 已落实 |
| CC0核对、保留原观测引用、不用原插画、不自行添加成品开源许可 | provenance、题面、公开说明 | 已落实 |
| 平台组织待确认，先按SOP完成本地题包和测试 | 四次真实Notebook、独立评分、资源、异常测试 | 已落实本地，线上待确认 |
| “AB榜必须分开，每个各占5%” | 当前308/17/17分层；源行与输入组合无交集；两榜各自计分 | 已落实；17.1条取整为各17条，实际各4.9708% |
| 完成SOP上线预填表，已知填好，未知标待确认 | 按SOP原六项表填写，合并项目／镜像／权限，区分提前确认与创建／试交后回填 | 已落实，使用v2独立双榜契约 |
| 预填表按SOP原表照填，操作后记录标创建后回填／试交后回填，合并额外重复项 | 上线预填表只保留原两列六项及必要命令、依据；去除具体班级课时和释放负责人 | 已落实 |
| “待确认都加粗” | 上线预填表所有待确认词 | 已落实 |
| 建公有GitHub仓库上传本题；不保留重复本地归档 | 当前只维护仓库delivery/v2；旧版由Git历史追溯 | 已落实本地；本轮结果完成后推送 |
| “这道题是新建的，确认一下先。” | 已确认新建赛事，删除续填分支；草稿ID创建后回填；本轮仅更新资料 | 已落实 |
| 预填表文件名加上项目名称，便于转发识别 | 上线预填表_Palmer Penguins企鹅体形分类.md；正文标题、导航和交付包同步更新 | 已落实 |
| 按SOP补原创中英文封面，1920×1080、16:9，不用原作者插画并同步题包／预填表／GitHub | fig两版原创PNG、提示词与尺寸哈希记录；预填表列两版文件，交付包包含 | 已落实，本地封面已视觉检查且各≤5 MB，平台上传后回填地址 |
| 再按SOP检查一遍，看看还有没有像封面这样漏掉的内容，有的话补齐，并同步本地和GitHub。 | SOP逐项核查记录、最终ZIP复跑、只训练集预览、只读评分验证、基础配置文案与完整复跑命令 | 已落实本地范围；线上步骤按阶段待确认或操作后回填 |
| 用户新要求记入清单，事实／设定／待确认分开 | 本附表、方案确认与上线预填表 | 已落实 |
| 固定当前划分及参数，补做去标准化和逐特征消融，并将结果分析补进落地报告、同步GitHub | 第7.2节及analysis/固定参数消融的脚本、结果、逐折与逐条证据 | 已完成实验和报告补充；不改正式模型及切分 |
'''
    report=f'''# Palmer Penguins 落地报告 v2（独立A/B，各约5%）

原本地验收日期：2026-12-14；2026-12-15补充固定参数消融及SOP复核结果。用途为商业课程兼历史练习；本地执行事实来自本版数据与实际运行。平台／组织及线上配置待确认。本版撤销273/69单测试集及分数字段镜像。

## 0. 文件结构与路径

当前交付目录：`problems/PENG20-01-palmer-penguins/delivery/v2/`。

```text
v2/
├── palmer_penguins_task/
│   ├── problem.md / problem_en.md / baseline.ipynb
│   ├── train/train.csv                         308条带标签
│   ├── test/val.csv / test.csv                 A17条／B17条，无标签
│   ├── test/sample_submission_val.csv / sample_submission_test.csv
│   ├── metrics/metrics.py / val_labels.csv / test_labels.csv
│   ├── requirements.txt / contract.json / README_delivery.md
│   └── provenance/ / fig/                    来源、CC0；原创中英文封面及生成记录
├── teacher/refresult.ipynb                     不进选手包
├── teacher/split_manifest.csv / split_audit.json
├── teacher/source_snapshot/ / dependency_*     固定源材料与依赖许可通知
├── teacher/method_comparison.json / *_val_predictions.csv / *_test_predictions.csv
├── tools/build.py / compare.py / verify.py / finalize.py
├── 验证记录/                                   4次执行、评分、资源、异常案例
├── 方案确认记录.md / 上线预填表_Palmer Penguins企鹅体形分类.md / 题包交接表_本地预填.md
├── SHA256SUMS.json / archives_sha256.json
└── palmer_penguins_*_v2.zip                    player、train、test、metrics、internal
```

## 1. 交付结论

已用同一固定源数据重新实施308训练、A17、B17；三个集合无重叠，两榜分别MacroF1。
Baseline A/B={ba:.6f}/{bb:.6f}；Ref A/B={ra:.6f}/{rb:.6f}。
两份Notebook各在干净目录执行local／DATA_PATH挂载两种入口，四次真实内核执行均成功；每份解两入口ZIP字节一致，重复评分一致。
评分测试{tests['passed']}/{tests['total']}通过；特别验证只改A不改变B、只改B不改变A，跨榜ID与调换文件被拒绝。
当前没有平台赛事、线上ID或真实提交，不能将本地结果写成上线通过。

## 2. 背景与任务

【资料事实】Palmer Penguins由Kristen Gorman和Palmer Station LTER公开，原项目为探索与可视化教学数据包，没有官方比赛切分、A/B榜或比赛评分。
[项目官网](https://allisonhorst.github.io/palmerpenguins/)、[原研究](https://doi.org/10.1371/journal.pone.0090081)。

【用户确认】初中入门商业课程兼历史练习；用喙长、喙深、鳍肢长（毫米）及体重（克）预测Adelie／Chinstrap／Gentoo。不是秘密答案的新盲榜，不承诺高区分度选拔。
【许可核查】使用本地已核查CC0包快照，SHA256与原核查一致。引用官方包与原始观测项目，不用原插画、不复制第三方教程代码、不引入预训练权重。
成品未指定开源许可证，GitHub公有不自动赋予新的开源许可。上游通知见provenance，依赖许可证据继承已有固定版本清单；未打包依赖二进制。

## 3. 数据设计

源344条，四测量全部缺失的2条排除（CSV数据行4、272，表头不计），得342条。
用户指定90%/5%/5%；理想307.8/17.1/17.1，以最大余数取整为308/17/17；实际90.0585%/4.9708%/4.9708%。
先按物种分层划308与34，再将34分层划为17与17，两步均random_state=20261214，未搜索种子或按测试成绩选切分。

| 部分 | 行数 | Adelie | Chinstrap | Gentoo | 选手可见 |
|---|---:|---:|---:|---:|---|
| 训练 | 308 | {audit_data['counts']['train']['Adelie']} | {audit_data['counts']['train']['Chinstrap']} | {audit_data['counts']['train']['Gentoo']} | 四测量及标签 |
| A/val | 17 | {audit_data['counts']['val']['Adelie']} | {audit_data['counts']['val']['Chinstrap']} | {audit_data['counts']['val']['Gentoo']} | ID及四测量，无标签 |
| B/test | 17 | {audit_data['counts']['test']['Adelie']} | {audit_data['counts']['test']['Chinstrap']} | {audit_data['counts']['test']['Gentoo']} | ID及四测量，无标签 |

源行、sample_id与四测量组合均两两无交集；每榜包含三种物种。原始映射只在teacher，评分标签只在metrics；player包不含它们。
岛屿、性别、年份和原始行号不作输入；不因未使用的性别缺失额外删记录。sample_submission全部填Adelie，仅作格式例子。
训练内部五折CV选择参数，标准化在Pipeline内逐折拟合。Ref不使用A/B标签调参；教师对照和评分可以访问标签。

**公开答案限制：**342条四测量组合唯一，公开源表可恢复标签，A/B互不重叠也不能使这些标签保密。用户已要求仓库公有。平台评分挂载仍应隔离，以保持正规流程。
本切分按行做教学练习，不声称跨个体、配对、年份或岛屿的严格外推；这种研究问题需另核原始采样依赖并重设分组。

## 4. 核心难点

| 教学点 | 数据体现与可学依据 | 实测或限制 |
|---|---|---|
| 组合体形信息 | 单体重不能稳定区分全部类别，训练标签和散点图可比较 | 体重、两项喙测量、四特征模型同切分对照，见第7节；不预设四特征在每个小榜都必胜 |
| 评价类别不均衡 | 各类训练数量不同，固定三类等权评价 | 多数类MacroF1与辅助准确率、逐类召回对照记录在method_comparison.json |
| 训练内部验证与小样本波动 | 五折只用308条训练；A/B各17条 | CV标准差不是置信区间；一次小榜分差不支持稳定能力排序 |

## 5. 方法背景：业界怎么做

| 方法 | 一般作用（方法经验） | 本题采用 |
|---|---|---|
| 标准化＋逻辑回归 | 简单、快速，多类线性边界，正则强度需验证 | Ref，小网格训练CV选C |
| 浅决策树 | 按测量阈值分组，易解释，深度影响复杂度 | 深度1/2/3训练CV比较 |
| 随机森林 | 多树组合，能表达非线性，小样本未必胜过简单方法 | 强通用对照，200树、有限网格 |
| 少特征分类 | 定位信息来自哪里 | 仅体重、仅两项喙测量对照 |

[Inria公开分类教学](https://inria.github.io/scikit-learn-mooc/python_scripts/trees_classification.html)、[Google教学](https://developers.google.com/machine-learning/decision-forests/practice)。
本次代码原创；不复用教程分数。Ref采用能在入门课程中解释的Pipeline与小范围CV，没有复杂领域机理或预训练模型。

## 6. 本题方法设计

Baseline从训练标签学习多数类DummyClassifier(most_frequent)，演示读数、预测与打包，不故意破坏算法。
随机森林200树，max_depth=3/None、min_samples_leaf=1/3，n_jobs=1；浅树比较深度1/2/3。
体重和两喙模型沿用逻辑回归的C网格。所有方法先完成训练五折CV再查看固定A/B结果；参数选择清单先保存为model_choices_before_holdout.json。
Ref用StandardScaler＋LogisticRegression(max_iter=2000)，C候选0.1/1/10/100，最终C={ref['best_params']['logisticregression__C']}。

```python
cv = StratifiedKFold(5, shuffle=True, random_state=20261214)
search = GridSearchCV(pipeline, {{'clf__C': [0.1, 1., 10., 100.]}},
                      scoring='f1_macro', cv=cv, n_jobs=1, refit=True)
search.fit(train[features], train['species'])
pred_a = search.predict(val[features])
pred_b = search.predict(test[features])
```

ZIP根有submission_val.csv与submission_test.csv，各17行，均为sample_id,species。评分先检查两份官方答案及A/B ID不重叠，再校验ZIP、文件、CSV和各榜ID，分别计算三类MacroF1。
public_a来自val，private_b来自test，分别返回；不镜像、不合并加权。任一文件不合格则整个提交status=false、有限数值字段0、退出1。只在内存读ZIP，不解压或执行选手内容。

## 7. 成绩对照

### 7.1 既有方法对照（各方法分别在训练内部调参）

同源数据版本、同一固定切分。CV是参与参数选择的均值±标准差，不是嵌套CV无偏估计或置信区间。

| 方法 | 训练CV MacroF1 | A MacroF1 | B MacroF1 | CV搜索＋重拟合秒 |
|---|---:|---:|---:|---:|
{rows}

保留实际结果，不为制造Ref优势再选切分或改模型。合理简单方法可接近或并列高分，按教学基准验收。
每榜17条，一条预测使该榜辅助准确率变化约5.88个百分点，MacroF1变化取决于类别。B中最小类仅3条，不把小分差解释成稳定能力差距。

{ablation_section}

### 7.3 Notebook与评分资源

| 解法 | 入口 | Notebook总秒（含启动） | 进程树采样峰值RSS MiB | 评分秒 |
|---|---|---:|---:|---:|
{resources}

本地{env['os']}，Python {env['python'].split()[0]}，sklearn {env['packages']['scikit-learn']}，物理核{env['physical_cpu_count']}／逻辑核{env['logical_cpu_count']}，主机内存{env['host_ram_gib']:.2f} GiB。
线程限制1，无GPU；完整环境和命令见environment.json及各次resource.json。RSS是50ms采样的进程树之和，可能重复共享页，不是精确高水位；CPU秒也是采样累计，短命进程可能漏计。
模型搜索秒不含导入或内核启动，与Notebook总秒口径不同。
建议预测CPU 2核2GiB180秒；评分CPU 1核256MiB30秒；只是本地测量后的候选，平台实际机型／镜像待确认并需全量复测。

## 附：需求清单

{requirements}

## 附：自检结果

| 检查 | 结果 | 证据／限制 |
|---|---|---|
| 308/17/17数量及取整 | 通过 | split_audit.json；342条全覆盖 |
| train/A/B源行、ID和特征键两两无重叠 | 通过 | split_manifest、delivery_checks |
| 两份Notebook各local／mounted | 通过 | 四次实际内核执行，ZIP一致；目录仅有合法输入 |
| 独立评分、重复评分 | 通过 | 每次judge/score.json及复评一致 |
| A/B成绩独立性 | 通过 | 完美B只改A得A0/B1；完美A只改B得A1/B0；不允许镜像 |
| 异常提交 | {tests['passed']}/{tests['total']}通过 | 双成员缺失／额外／重复、跨榜ID、旧单CSV、乱序、格式、非法类、链接、加密、路径、体积、缺官方答案及官方集合重叠等 |
| 手算与独立指标实现 | 通过 | 1/6手算及sklearn三类宏F1对照 |
| 最终ZIP与训练预览 | 通过 | 从发布ZIP完成4次完整执行＋2次仅训练集预览；修正A/B读取时机，预测ZIP字节不变 |
| 只读脚本与答案 | 2/2通过 | Windows只读属性下两份解评分成功、受保护文件哈希不变；线上隔离仍需实测 |
| 保护评分环境 | 通过本地功能测试 | 脚本及答案哈希不变，不输出答案或内部路径；不是完整安全审计 |
| 选手包不含教师答案或Ref | 通过 | 白名单打包，参考解和指标资源独立保管；互联网公开标签另明确披露 |
| 中英文、单位、提交契约一致 | 已核对 | 两榜各17条、两个CSV、MacroF1独立计算 |
| 原创中英文封面 | 通过本地资产检查 | 两版均1920×1080、16:9 PNG，各≤5 MB；文字和构图已检查，未用原作者插画；平台封面URL上传后回填 |
| 无原作者插画／预训练权重及数据许可留存 | 通过指定材料范围 | CC0源文件与原观测引用、依赖清单；两版封面为本次原创AI生成，不是原作者插画 |
| 平台挂载／权限／计费／真实试交 | 未运行，待确认 | 当前只完成本地v2；未创建赛事或线上资源 |

本轮完整逐项证据与待办分阶段记录见[SOP复核报告](SOP逐项复核报告_Palmer%20Penguins企鹅体形分类.md)。

后续：第3步本地复核已完成，等待用户确认交给上传；上线前用预填表与东奕汐对齐组织、资源／扣费、镜像、权限、赛制和各项动作。GitHub公开不代表平台上传、计费、分享或发布授权。
'''
    write(ROOT/'落地报告_v2.md',report)
    write(ROOT/'题包交接表_本地预填.md',f'''# PENG20-01 题包交接表（v2本地预填）

## 1. 题目信息

| 字段 | 本题值 |
|---|---|
| 题目名称／简称 | 企鹅体形分类：三种企鹅的测量练习／palmer_penguins |
| 题号／建议标签 | PENG20-01／PalmerPenguins体形分类（平台查重待确认） |
| 题包版本／路径 | v2／problems/PENG20-01-palmer-penguins/delivery/v2；SHA256SUMS.json及archives_sha256.json |
| 落地报告 | 落地报告_v2.md；本轮SOP逐项复核报告与中英上线基础文案见同目录 |
| 用途及公开状态 | 商业课程兼历史练习；初中入门；用户授权公有GitHub；成品未指定开源许可 |

## 2. 文件与数据集

| 字段 | 本题值 |
|---|---|
| 中英文题面／封面／公开模块 | problem.md／problem_en.md；fig/cover_zh_1920x1080.png、fig/cover_en_1920x1080.png，均1920×1080、16:9、PNG且≤5 MB；无公开模块 |
| Baseline | palmer_penguins_task/baseline.ipynb |
| Ref（不进选手包） | teacher/refresult.ipynb |
| train | train.csv，308条带标签；原数据许可及引用 |
| test | val.csv（A17条）、test.csv（B17条），两份sample_submission_*.csv格式示例 |
| metrics | 根metrics.py、val_labels.csv、test_labels.csv |
| 依赖 | requirements.txt；测试tools/requirements-test.txt；评分仅标准库 |
| 选手材料包 | palmer_penguins_player_v2.zip |

## 3. 提交与评分契约

| 字段 | 本题值 |
|---|---|
| 提交方式／文件 | Notebook代码执行／submission.ipynb |
| 产物 | submission.zip，根submission_val.csv和submission_test.csv，各17行sample_id,species |
| 测试输入 | DATA_PATH根val.csv和test.csv；fallback ./test |
| 训练输入 | ./train/train.csv；线上完整挂载路径待确认并需适配 |
| 评分入口 | 独立目录python metrics.py，答案两CSV及新submission.zip已放入，写score.json |
| 指标／方向 | 固定三类MacroF1，0—1，越大越好；两榜分别计分 |
| A／B字段 | public_a=A17条；private_b=B另外17条；样本无交集，分数字段不镜像 |

## 4. 运行与验收

| 字段 | 本题值 |
|---|---|
| Baseline A/B | {ba:.10f} / {bb:.10f} |
| Ref A/B | {ra:.10f} / {rb:.10f} |
| Baseline local／mounted秒 | {by['baseline','local']['notebook_resource']['wall_seconds']:.3f} / {by['baseline','mounted']['notebook_resource']['wall_seconds']:.3f}，含启动 |
| Ref local／mounted秒 | {by['reference','local']['notebook_resource']['wall_seconds']:.3f} / {by['reference','mounted']['notebook_resource']['wall_seconds']:.3f}，含启动 |
| GPU／本地环境 | 无GPU；Windows、Python {env['python'].split()[0]}、sklearn {env['packages']['scikit-learn']}；完整见environment.json |
| 本地链路 | 4次Notebook→双成员ZIP→独立评分成功；重复评分和两入口一致；{tests['passed']}/{tests['total']}评分案例通过 |
| 在线验证 | 未运行；平台、组织、镜像、真实挂载及权限待确认 |
| 当前阶段 | 第3步本地复核完成；最终交付与平台动作待确认 |

## 5. 建议比赛设置

| 字段 | 本题值 |
|---|---|
| A榜／B榜 | 独立A/B，各约5%，17条；建议A赛中反馈、B赛后展示，实际开关／时间待确认 |
| 赛后提交／总次数／每日次数 | 待确认／待确认／待确认 |
| 题面数据／Baseline入口 | 赛事详情页数据集／Baseline标签页 |
| 预测／评分资源候选 | CPU 2核2GiB180秒／CPU 1核256MiB30秒，平台须复测 |
| 平台／组织／资源项目／扣费／分享范围／已有镜像选择 | 待确认；新建资源ID及链接创建后回填，真实提交ID与线上成绩试交后回填；本轮未进行线上操作 |
''')
    write(ROOT/'README.md','''# Palmer Penguins 本地交付 v2

当前唯一维护版本：308训练、A17、B17（90%/5%/5%最大余数取整）；三组互不重叠，A/B独立MacroF1，无镜像字段。
先读方案确认记录.md、落地报告_v2.md和上线预填表_Palmer Penguins企鹅体形分类.md。教师标准题包含评分答案，不整体挂给选手；player ZIP排除教师材料。
用户授权公有GitHub，数据／答案公开，按历史练习使用；不添加成品开源许可证，不用原插画。
旧版不保留额外本地副本，由Git历史追溯。平台与组织待确认，尚未线上上传或验分。
''')
    cover_notice='\n## 原创封面\n\n中英文赛事封面已补齐，均为1920×1080、16:9 PNG且各≤5 MB。文件位于palmer_penguins_task/fig/（从题包目录看为fig/），中文cover_zh_1920x1080.png，英文cover_en_1920x1080.png；提示词及检查记录同目录保存。未使用原作者插画。\n'
    for readme_path in [TASK/'README_delivery.md',ROOT/'README.md']:
        write(readme_path,readme_path.read_text(encoding='utf8')+cover_notice)
    audit_notice='\n## 本地安装与复跑入口\n\n以下命令从交付根目录`delivery/v2`执行，而不是从`palmer_penguins_task/`子目录执行：\n\n```sh\npython -m pip install -r palmer_penguins_task/requirements.txt -r tools/requirements-test.txt\npython tools/sop_audit.py\n```\n\n安装命令用于准备新的Python环境；现有环境已满足依赖时无需重复安装。模型依赖与Notebook运行工具的两个清单路径均已写全。SOP复核从实际发布ZIP读取输入与代码，自动使用临时目录复跑两份解的两种入口、仅训练集预览及评分测试；完成后删除临时输入副本，输出`验证记录/SOP复核结果.json`，默认不覆盖原始正式验证记录。\n\nBaseline只挂训练集时可先运行读取数据和训练模型单元；最后的推理单元必须有`DATA_PATH`或本地`test/`，缺少A/B输入时会明确报错，不生成伪造提交。\n'
    for readme_path in [TASK/'README_delivery.md',ROOT/'README.md']:
        write(readme_path,readme_path.read_text(encoding='utf8')+audit_notice)
    write(ROOT/'README.md',(ROOT/'README.md').read_text(encoding='utf8')+'\n## SOP逐项复核\n\n补齐项、逐项结果与线上阶段记录见[SOP逐项复核报告](SOP逐项复核报告_Palmer%20Penguins企鹅体形分类.md)；可粘贴的[中英文上线基础配置文案](上线基础配置文案_Palmer%20Penguins企鹅体形分类.md)另存，不扩展SOP六项预填表。\n')
    player=[TASK/n for n in ['problem.md','problem_en.md','baseline.ipynb','requirements.txt']]
    for folder in ['train','test','fig','provenance']:
        player += [p for p in (TASK/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    archive(ROOT/'palmer_penguins_player_v2.zip',[(p.relative_to(TASK).as_posix(),p) for p in player])
    sources=[p for p in (TASK/'provenance').rglob('*') if p.is_file()]
    archive(ROOT/'palmer_penguins_train_v2.zip',[('train.csv',TASK/'train/train.csv')]+[(p.relative_to(TASK).as_posix(),p) for p in sources])
    archive(ROOT/'palmer_penguins_test_v2.zip',[(p.name,p) for p in (TASK/'test').glob('*.csv')])
    archive(ROOT/'palmer_penguins_metrics_v2.zip',[(p.name,p) for p in (TASK/'metrics').iterdir() if p.suffix in {'.py','.csv'}])
    with zipfile.ZipFile(ROOT/'palmer_penguins_player_v2.zip') as z:
        assert not any(n.startswith(('teacher/','metrics/')) for n in z.namelist())
    files=[]
    for folder in ['palmer_penguins_task','teacher','tools','验证记录']:
        files += [p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in {'.pyc','.pyo'}]
    files += list(ROOT.glob('*.md'))
    dump(ROOT/'SHA256SUMS.json',{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)})
    internal_entries=[(p.relative_to(ROOT).as_posix(),p) for p in files+[ROOT/'SHA256SUMS.json']]
    evidence_dir=ROOT.parents[1]/'analysis/固定参数消融'
    if not evidence_dir.is_dir():
        evidence_dir=ROOT/'analysis/固定参数消融'
    for name in ['run_ablation.py','results.json','summary.csv','实验报告.md','input_compatibility.json']:
        evidence_file=evidence_dir/name
        if evidence_file.is_file():
            internal_entries.append(('analysis/固定参数消融/'+name,evidence_file))
    archive(ROOT/'palmer_penguins_internal_v2.zip',internal_entries)
    packages=sorted(ROOT.glob('palmer_penguins_*_v2.zip'))
    dump(ROOT/'archives_sha256.json',{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in packages})
    print(json.dumps({'version':'v2','split':[308,17,17],'A_B_independent':True,
        'baseline':[ba,bb],'reference':[ra,rb],'scorer_tests':[tests['passed'],tests['total']],
        'packages':{p.name:p.stat().st_size for p in packages}},ensure_ascii=False))


if __name__=='__main__':
    main()
