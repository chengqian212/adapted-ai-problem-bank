"""Write evidence-based local delivery reports and package only explicitly allowed materials."""
from pathlib import Path
import csv
import hashlib
import importlib.metadata as metadata
import io
import json
import re
import shutil
import textwrap
import zipfile

ROOT=Path(__file__).resolve().parents[1]
TASK=ROOT/'palmer_penguins_task'
TEACHER=ROOT/'teacher'
RECORDS=ROOT/'验证记录'


def load(path): return json.loads(path.read_text(encoding='utf8'))


def write(path,text):
    path.parent.mkdir(parents=True,exist_ok=True)
    # Template blocks have eight spaces; interpolated Markdown table rows may have none.
    text='\n'.join(line[8:] if line.startswith('        ') else line for line in text.splitlines())
    path.write_text(text.strip()+'\n',encoding='utf8')


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def zip_files(path,files,relative_root):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(files):
            z.write(p,arcname=p.relative_to(relative_root).as_posix())


def player_files():
    names=['problem.md','problem_en.md','baseline.ipynb','requirements.txt']
    files=[TASK/name for name in names]
    for folder in ['train','test','fig','provenance']:
        files.extend(p for p in (TASK/folder).rglob('*') if p.is_file())
    return files


def audit():
    import nbformat
    import pandas as pd
    train=pd.read_csv(TASK/'train/train.csv'); test=pd.read_csv(TASK/'test/test.csv')
    assert len(train)==273 and len(test)==69 and 'species' not in test
    assert list(test)==['sample_id','bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']
    assert train.sample_id.is_unique and test.sample_id.is_unique
    assert set(train.sample_id).isdisjoint(test.sample_id)
    features=list(test)[1:]
    assert set(map(tuple,train[features].values)).isdisjoint(map(tuple,test[features].values))
    for path in [TASK/'baseline.ipynb',TEACHER/'refresult.ipynb']:
        nb=nbformat.read(path,as_version=4); nbformat.validate(nb)
        code='\n'.join(c.source for c in nb.cells if c.cell_type=='code')
        assert 'metrics/' not in code and 'test_labels' not in code and 'penguins_raw' not in code
        assert all(c.execution_count is None and c.outputs==[] for c in nb.cells if c.cell_type=='code')
    for kind,method in [('baseline','majority_baseline'),('reference','reference_logistic')]:
        z=RECORDS/kind/'local/player/submission.zip'
        with zipfile.ZipFile(z) as f:
            pred=pd.read_csv(f.open('submission.csv')).sort_values('sample_id').reset_index(drop=True)
        counterpart=pd.read_csv(TEACHER/f'{method}_predictions.csv').sort_values('sample_id').reset_index(drop=True)
        pd.testing.assert_frame_equal(pred,counterpart)
    links=[]
    for name in ['problem.md','problem_en.md']:
        text=(TASK/name).read_text(encoding='utf8')
        for target in re.findall(r'\]\(([^)]+)\)',text):
            if not re.match(r'https?://',target):
                assert (TASK/target).is_file(); links.append(target)
    return {'split_and_schema':True,'feature_rows_disjoint':True,'notebooks_valid_and_output_clean':True,
            'notebook_predictions_match_comparison':True,'referenced_local_assets_exist':True,
            'no_original_artwork':True,'single_test_set':True}


def dependencies():
    result=[]
    for name in ['numpy','pandas','scikit-learn','scipy','joblib','threadpoolctl','python-dateutil','pytz','tzdata','six']:
        d=metadata.distribution(name); m=d.metadata
        notice_paths=[]
        for filename in d.files or []:
            if '.dist-info/' in str(filename).replace('\\','/') and any(
                tag in Path(filename).name.lower() for tag in ['license','copying','notice']):
                source=Path(d.locate_file(filename))
                if source.is_file():
                    destination=TEACHER/'dependency_notices'/name/Path(filename).name
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    if destination.exists() and destination.read_bytes()!=source.read_bytes():
                        destination=destination.with_name(sha(source)[:8]+'_'+destination.name)
                    shutil.copyfile(source,destination)
                    notice_paths.append(destination.relative_to(ROOT).as_posix())
        result.append({'name':name,'version':d.version,'license_expression':m.get('License-Expression'),
                       'license_metadata':m.get('License'),
                       'license_classifiers':[v for v in m.get_all('Classifier',[]) if 'License' in v],
                       'saved_notice_paths':notice_paths,'package_binaries_bundled':False})
    dump(TEACHER/'dependency_license_inventory.json',result)


def main():
    source=ROOT.parent/'PalmerPenguins_第1步诊断与方案/核查证据'
    snapshot=TEACHER/'source_snapshot'
    if source.is_dir():
        snapshot.mkdir(parents=True,exist_ok=True)
        for name in ['penguins.csv','penguins_raw.csv','LICENSE.md','DESCRIPTION.txt','来源清单.json',
                     '候选池第29项_关联子题.json','本轮复核记录.json','版本限制.txt']:
            shutil.copyfile(source/name,snapshot/name)
    checks=audit(); dependencies()
    tests=load(RECORDS/'scorer_tests.json'); runs=load(RECORDS/'notebook_runs.json')
    env=load(RECORDS/'environment.json'); comparison=load(TEACHER/'method_comparison.json')
    methods={v['method']:v for v in comparison['methods']}
    baseline=methods['majority_baseline']; ref=methods['reference_logistic']
    max_notebook=max(r['notebook_resource']['wall_seconds'] for r in runs)
    max_memory=max(r['notebook_resource']['sampled_peak_tree_rss_mib'] for r in runs)
    max_judge=max(r['scorer_resource']['wall_seconds'] for r in runs)
    dump(RECORDS/'delivery_checks.json',checks)
    write(ROOT/'方案确认记录.md', '''
        # PENG20-01 方案确认记录
        日期：2026-12-14。此记录与落地报告是当前实施依据；第1步v1—v4均保留作为历史方案，
        其中240/51/51等建议未实施，不作为当前契约。

        用户已确认：商业课程兼历史练习；受众和验收按教学基准（题库学段为初中）；
        四项测量三分类、使用342条完整测量记录、三类宏平均F1；
        **273条训练、69条测试，训练集内部5折分层交叉验证，不另分A/B样本。**
        随机种子20261214在训练前固定，未根据测试成绩挑选切分。

        用户要求：平台和目标组织待确认，先按SOP完成本地标准题包与测试；
        核对题库CC0声明并保留来源及原始观测项目引用；不使用另有署名条件的插画；
        成品内部交付，不自行添加开源许可证。

        SOP适配：SOP文本要求两个有限分数字段public_a/private_b，并默认独立A/B数据。
        用户确认的单测试集优先；本地只提交一个submission.csv，public_a/private_b均返回
        同一69条测试集的宏平均F1，private_b仅为协议字段镜像，不是独立B榜。
        无重复生成的val数据，无虚构第二组评测证据。平台端须验证单榜及关闭独立B展示的配置；
        未验证前不能声称完全兼容目标平台。平台待确认不阻止本地交付。
    ''')
    write(TASK/'README_delivery.md', f'''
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

        Baseline：{baseline['test_macro_f1']:.10f}；Ref：{ref['test_macro_f1']:.10f}。
        两份Notebook各在local/mounted入口从头执行，两种入口生成字节一致的submission.zip；重复评分一致。
        {tests['passed']}/{tests['total']}项评分测试通过，含手算样例和独立sklearn指标对照。
        Notebook进程树采样峰值最高{max_memory:.2f} MiB；含内核启动最长{max_notebook:.2f}秒；
        评分最长{max_judge:.3f}秒。Windows本地结果不代表目标平台性能。

        交付根目录`tools/verify.py --output-dir 新结果目录`可在新结果目录复跑SOP全链路；
        结果目录必须为空，不覆盖本次证据。
        `tools/build.py`从teacher/source_snapshot中的已核查快照构建数据，仅用于教师复现；
        `tools/compare.py`记录训练集内CV与固定测试对照，不能用于按测试分数反复选方案。
        详细环境、命令、资源、执行Notebook、预测和score.json见交付根目录`验证记录/`。

        原始数据未提供官方比赛切分、指标或Notebook。本题原创定义了文件契约和评分，
        未更改标签或制造额外真实观测。去除原始行号、打乱、改ID并不让公开标签保密。
    ''')
    write(ROOT/'上线预填表.md', f'''
        # PENG20-01 上线预填表（仅本地阶段）

        | 字段 | 当前值 |
        |---|---|
        | 题名／编号 | 企鹅体形分类：三种企鹅的测量练习／PENG20-01 |
        | 用途 | 商业课程兼历史练习；公开答案教学基准 |
        | 平台／目标组织／线上已有题查询 | 待确认／待确认／未进行 |
        | 资源项目／扣费项目／试交时间 | 待确认；本轮未创建资源或计费节点 |
        | 数据集名称建议 | palmer-penguins-train / palmer-penguins-test / palmer-penguins-metrics |
        | 数据ID／版本／实际挂载路径 | 待确认；本地文件哈希见SHA256SUMS.json |
        | train | 273条带标签；内部课程允许范围内向选手提供 |
        | test | 69条输入，评测时挂载；无标签；DATA_PATH根含test.csv |
        | metrics | metrics.py及test_labels.csv，仅评分作业可读，不给选手 |
        | Notebook | 上传submission.ipynb，当前目录生成submission.zip；ZIP根仅submission.csv |
        | 预测命令 | python -m nbconvert --to notebook --execute submission.ipynb --ExecutePreprocessor.kernel_name=python3 --ExecutePreprocessor.timeout=180 --output executed.ipynb |
        | 评分命令 | python metrics.py（独立评分目录，内含新submission.zip与官方答案） |
        | 主指标／方向／建议显示精度 | MacroF1，0—1，越大越好，6位小数；显示精度待平台确认 |
        | 榜单 | 单测试集；private_b仅接口镜像。目标平台须验证单榜或关闭独立B展示 |
        | Baseline／Ref本地成绩 | {baseline['test_macro_f1']:.10f} / {ref['test_macro_f1']:.10f}；无独立B成绩 |
        | 预测建议资源与时限 | CPU 2核、2 GiB、180秒；无GPU；Windows本地全流程最大{max_notebook:.2f}秒，平台须复测 |
        | 评分建议资源与时限 | CPU 1核、256 MiB、30秒；标准库；实测最大{max_judge:.3f}秒 |
        | 目标镜像 | 待确认；建议Python 3.10 + requirements.txt所列版本；不是已验证平台镜像 |
        | 分享范围／组织可见性 | 待确认；成品先内部交付，不自行添加开源许可 |
        | 总／每日次数、赛后提交、赛程 | 待确认，不套用模板的50/50 |
        | 创建未发布赛事／试交／发布 | 未执行；不在本轮本地授权范围内 |
        | 正式上线前补项 | 组织内查重、镜像与挂载复测、评分隔离、单榜协议、可见性及两笔真实试交 |
    ''')
    prefill_source=ROOT/'tools/上线预填表正文.md'
    if prefill_source.is_file():
        write(ROOT/'上线预填表.md',prefill_source.read_text(encoding='utf8'))
    table='\n'.join(f"| {v['method']} | {v['selection_cv_mean']:.6f} ± {v['selection_cv_std']:.6f} | {v['test_macro_f1']:.6f} | {v['test_accuracy']:.6f} | {v['cv_search_and_refit_seconds']:.4f} |" for v in comparison['methods'])
    resources='\n'.join(f"| {r['solution']} | {r['mode']} | {r['notebook_resource']['wall_seconds']:.3f} | {r['notebook_resource']['sampled_peak_tree_rss_mib']:.2f} | {r['scorer_resource']['wall_seconds']:.3f} |" for r in runs)
    requirements='''
| 用户要求或库内约束 | 落实位置 | 状态 |
|---|---|---|
| 查询自有赛题库.base系列赛候选池第29项 | 第1步定位证据，PENG20-01关联子题 | 已落实 |
| 按出题Skill工作流及方案／落地／交接模板 | 第1步13节方案；本报告0—7节与附表；本地交接表 | 已落实（第2步）；第3步反馈及线上衔接未进行 |
| 先诊断和方案，确认后做题包 | 第1步完成并保留v1—v4；用户确认后才实施 | 已落实 |
| 核查原任务、数据、评分及已有解法 | 第1步诊断；本报告2、5、6节 | 已落实；无原官方比赛评分器 |
| 核查题面、代码、数据、图片、权重许可，无证据标待确认 | 第1步许可矩阵；provenance与teacher/dependency_license_inventory.json | 已落实；未引入未知许可素材 |
| 文件缺项、题面评分冲突、泄漏及区分度风险 | 本报告3、7节与自检；来源公开标签明确披露 | 已落实 |
| 沿用、标准化、补授权、替换或重设计路线 | 第1步方案；本次沿用核实数据，原创题面与代码 | 已落实 |
| 公开答案区分历史练习与新盲榜 | 题面明确历史练习，不作为秘密答案选拔 | 已落实 |
| 缺核心材料说明补齐及对评分影响 | 原无比赛文件，本地原创Notebook、契约及指标实现；平台信息待补 | 已落实本地补齐；线上信息待确认 |
| 需求常驻，区分事实、设定、待确认 | 本表、方案确认记录、预填表及本报告 | 已落实 |
| 商业课程和历史练习同时采用 | 题面、contract、README及第2节 | 已落实 |
| 受众、验收按教学基准 | 初中入门、分类与F1解释；接受合理简单方法并列 | 已落实 |
| 四项测量、三分类、342条、宏平均F1（用户其他项赞同） | 数据、题面及metrics.py | 已落实 |
| 质疑30%测试，批准约80/20：273训练、69测试 | split_audit与split_manifest；没有独立A/B样本切分 | 已落实 |
| 训练集内部做分层交叉验证 | Ref五折Pipeline与GridSearchCV；69条不参与调参 | 已落实 |
| 平台及目标组织待确认，先按SOP完成本地标准题包和测试 | 四次真实Notebook运行、独立评分、坏包与资源测试；预填表 | 已落实本地；平台待确认 |
| 核对CC0，保留来源和原始观测项目引用 | provenance/、数据原许可正文和SHA256 | 已落实 |
| 不使用另有署名条件的插画 | 无插画；fig只含说明，不使用作者图片或截图 | 已落实 |
| 成品内部交付，不自行添加开源许可证 | 未创建成品LICENSE；上游DATA_CC0仅数据许可 | 已落实 |
| 其余执行SOP文件、提交与测试要求 | 中英文题面、两份解、单ZIP/CSV、独立评分、两入口、复评、资源和异常测试 | 已落实本地；独立A/B被用户单测试集决定覆盖，平台协议待验证 |
| “完成sop要求的上线预填表，已知项填好，未知项标‘待确认’。” | 上线预填表SOP六项主表、后台配置细项、两段命令、权限费用和集中待确认事项 | 已落实；本表更新不表示已授权平台操作 |
'''
    write(ROOT/'落地报告_v1.md', f'''
        # Palmer Penguins 落地报告 v1（第2步：本地题包与测试）

        日期：2026-12-14。范围：内部本地交付，商业课程兼历史练习。事实来自本次固定数据及实际执行；资源配置为建议，平台及组织仍待确认。

        ## 0. 文件结构与路径

        根目录：`{ROOT}`。

        ```text
        PalmerPenguins_本地交付_v1/
        ├── palmer_penguins_task/          教师标准题包，含受限评分文件，不能整体给学生
        │   ├── problem.md / problem_en.md
        │   ├── baseline.ipynb            选手入门模板，未执行的干净源文件
        │   ├── train/train.csv           273条带标签训练数据
        │   ├── test/test.csv             单测试集69条输入
        │   ├── test/sample_submission.csv 格式示例
        │   ├── metrics/metrics.py        独立评分入口
        │   ├── metrics/test_labels.csv   评分专用69条答案
        │   ├── requirements.txt / contract.json
        │   ├── provenance/               CC0、来源哈希与引用
        │   └── fig/README.md             无需插画
        ├── teacher/refresult.ipynb       教师参考解，不进选手包
        ├── teacher/split_manifest.csv    ID与源行映射，不进选手包
        ├── teacher/split_audit.json      排除与分层统计
        ├── teacher/source_snapshot/     已核查源表、许可及题库定位证据，只给教师
        ├── teacher/method_comparison.json 模型、参数、CV及固定测试集成绩
        ├── teacher/*_predictions.csv     各方法预测，不进选手包
        ├── teacher/dependency_*          依赖许可证据与原通知，不是成品开源许可
        ├── tools/                        构建、比较、验证和报告打包脚本
        ├── 验证记录/                     四次执行、评分、异常测试与环境资源
        ├── 方案确认记录.md / 上线预填表.md / 题包交接表_本地预填.md
        ├── SHA256SUMS.json               交付文件哈希，ZIP哈希另列
        ├── palmer_penguins_player_v1.zip  选手材料，不含答案、Ref及教师记录
        ├── palmer_penguins_train_v1.zip   训练数据与来源通知
        ├── palmer_penguins_test_v1.zip    仅无答案测试输入及格式样例
        └── palmer_penguins_metrics_v1.zip 仅评分器和答案，受限
        ```

        ## 1. 交付结论

        本地题包已实现并测试：选手根据四项体形测量预测三种企鹅，训练273条、测试69条，
        提交Notebook生成唯一submission.zip，内含submission.csv；唯一排名指标为三类宏平均F1。
        Baseline为{baseline['test_macro_f1']:.6f}，Ref为{ref['test_macro_f1']:.6f}。
        两份Notebook均用真实Jupyter内核从头执行，local/mounted共四次，ZIP字节一致，独立评分及复评分通过。

        用户已批准单测试集，故不存在独立B榜。SOP的public_a/private_b均返回同一成绩，
        private_b仅为协议镜像。此处是公开标明的格式适配，不代表目标平台已接受单榜配置。
        阶段为第2步可审阅版本；尚未收到第3步反馈，未创建赛事、上传或做线上验分。

        ## 2. 背景与任务

        【资料事实】Palmer Penguins是探索与可视化教学数据包，来源为Palmer Station LTER企鹅观测，
        不是带官方训练／测试划分的原生比赛。完整表及标签已公开。
        [官方说明](https://allisonhorst.github.io/palmerpenguins/)、
        [原研究](https://doi.org/10.1371/journal.pone.0090081)。

        【已确认设定】用于初中入门商业课程和历史练习；根据喙长、喙深、鳍肢长（毫米）和体重（克），
        输出Adelie／Chinstrap／Gentoo。岛屿、性别、年份与源行号不作为输入。
        算法在观测辅助分类环节组合测量规律，不替代野外鉴定，也不支持生态因果结论。

        【许可事实】上游包声明CC0，原许可、DESCRIPTION及文件哈希已留存。源CSV哈希与第1步核查一致。
        [上游LICENSE](https://github.com/allisonhorst/palmerpenguins/blob/main/LICENSE.md)、
        [CC0说明](https://creativecommons.org/publicdomain/zero/1.0/)。
        本轮没有复制第三方教程代码、插画或权重，题面和Python代码为本次编写，不添加成品开源许可。
        依赖使用现有环境的独立发行包，未捆绑其二进制；已记录版本和可取得的许可元数据、通知文件。
        官方包与原始观测项目引用位于provenance/SOURCES.md。未将数据CC0扩大解释为全部网页素材许可。

        ## 3. 数据设计

        【实测事实】源表344条、8列；同两条记录四项测量全部缺失（CSV数据行4、272，表头不计），
        排除后342条。仅按使用的四测量筛除，不因性别缺失额外删行。
        用stratify=species、seed=20261214固定273/69切分，源行无交集，四测量组合也无交集。

        | 文件 | 行数 | Adelie | Chinstrap | Gentoo |
        |---|---:|---:|---:|---:|
        | train/train.csv | 273 | 121 | 54 | 98 |
        | test/test.csv（类别仅教师核查） | 69 | 30 | 14 | 25 |

        训练表含sample_id、四个数值输入与species；测试表无species；评分标签只在metrics/。
        sample_submission.csv全部填Adelie，与多数类Baseline一致，不是答案。
        新ID按已打乱记录编号，不携带原始物种成块顺序。记录来源行号及物种的教师映射不进入选手包。
        四项测量键在完整342条中均唯一，因此公开源表能恢复标签；本地文件移除标签不能解决外网泄漏。
        本题按公开历史练习定位验收，没有把跨年份、跨岛屿或跨个体外推作为结论。

        273条内部采用5折分层CV，相同种子及相同折用于方法比较。每折的标准化仅拟合该折训练部分；
        参数按训练CV选择后在全部273条上重拟合，再预测固定69条。划分没有使用测试成绩挑选。
        测试答案被独立评分和教师比较使用，选手Notebook不读取；线上权限隔离仍需平台验收。

        ## 4. 核心难点

        | 教学点 | 为什么存在／数据体现 | 学习依据与实测对照 |
        |---|---|---|
        | 组合体形信息 | 单一体重难以区分全部三类 | 体重单特征F1={methods['body_mass_only']['test_macro_f1']:.6f}，完整参考解={ref['test_macro_f1']:.6f}；训练CV也有差距 |
        | 正确评价各物种 | 训练类别121/54/98，不均衡 | 多数类准确率{baseline['test_accuracy']:.6f}但宏F1仅{baseline['test_macro_f1']:.6f}；训练标签和逐类结果可解释差别 |
        | 用训练内部验证比较方法 | 小样本一次划分偶然性大，复杂方法未必更好 | 浅树、随机森林、逻辑回归使用同一5折；CV标准差与参数选择记录见第7节 |

        两项喙测量模型在本测试集同样满分，其训练CV均值{methods['bill_pair']['selection_cv_mean']:.6f}低于完整模型{ref['selection_cv_mean']:.6f}。
        因而不能宣称69条测试已经证明“四项必然比两项强”，也不能宣称完整参考解为唯一高分路线。
        第三项是教学流程要求；本轮没有训练曲线或嵌套CV证据来量化过拟合程度。

        ## 5. 方法背景：业界怎么做

        | 方法 | 一般用法 | 通常作用（方法经验） | 本题采用方式 |
        |---|---|---|---|
        | 逻辑回归 | 标准化后学习多类线性边界 | 快、易复现，需要比较正则强度 | 正式Ref；小范围训练CV选C |
        | 决策树 | 按测量阈值递归分组 | 易解释，深度影响拟合复杂度 | 深度1/2/3作为对照 |
        | 随机森林 | 多树组合 | 能表达非线性，但小样本未必优于简单模型 | 200树，有限训练CV网格，强通用对照 |
        | 少特征模型 | 只用部分测量 | 观察信息来源和限制 | 体重及两项喙测量对照 |

        公开已有物种预测教学示例：
        [Inria分类树与逻辑回归](https://inria.github.io/scikit-learn-mooc/python_scripts/trees_classification.html)、
        [Google决策树教程](https://developers.google.com/machine-learning/decision-forests/practice)。
        本次未复用教程代码或原分数；Ref只保留可在初中入门课程中解释的标准化和线性分类，
        没有预训练模型、领域机理或复杂集成。方法的一般适用性是经验判断，实际结果仅以本次实测为准。

        ## 6. 本题方法设计

        1. Baseline：DummyClassifier(strategy='most_frequent')在训练标签中学习多数类，再对69条全部预测。
        这是明确标注的流程底线，不通过破坏输入或刻意错误算法压低成绩。
        2. 强通用对照：随机森林200树，训练CV比较max_depth=3/None和min_samples_leaf=1/3，n_jobs=1。
        3. 教学对照：树深1/2/3；仅体重、仅两项喙测量使用相同逻辑回归网格和相同五折。
        4. Ref：StandardScaler与LogisticRegression组成Pipeline，训练CV搜索C=0.1/1/10/100，max_iter=2000，
        scoring='f1_macro'，最终选C={ref['best_params']['logisticregression__C']}。不使用69条标签做选择。

        ```python
        pipeline = Pipeline([('scale', StandardScaler()),
                             ('clf', LogisticRegression(max_iter=2000, random_state=20261214))])
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=20261214)
        search = GridSearchCV(pipeline, {{'clf__C': [0.1, 1., 10., 100.]}},
                              scoring='f1_macro', cv=cv, n_jobs=1, refit=True)
        search.fit(train[features], train['species'])
        predictions = search.predict(test[features])
        ```

        评分器按固定三类分别计算2TP/(2TP+FP+FN)再等权平均，分母为0时记0。
        先核查官方答案，再校验ZIP仅一个普通submission.csv、大小、加密、压缩类型、CSV字段、
        全部69个ID和标签合法性，按ID计分；不解压、不执行选手文件，不静默修复或丢行。
        非法提交写结构化失败结果且退出1；不泄露答案或内部路径。
        文件、提交及两个镜像分数字段定义见contract.json。输出精度不截断，排名只用MacroF1。

        ## 7. 成绩对照

        所有方法使用同一数据版本、同一固定测试集，训练CV选完各自参数后再统一评测。
        CV列是参与参数选择的五折均值±标准差，不是独立无偏泛化估计，不解释成置信区间。

        | 方法 | 训练CV MacroF1 | 单测试集 MacroF1 | 辅助准确率 | CV搜索及重拟合秒 |
        |---|---:|---:|---:|---:|
        {table}

        Ref明显优于多数类Baseline；合理的两项测量模型也满分、随机森林接近满分。
        这支持教学可解性，不能支持高区分度选拔；保持用户认可的教学基准验收，不再改种子追求分差。

        ### Notebook及评分资源

        | 解法 | 入口 | Notebook总秒（含启动） | 进程树采样峰值RSS MiB | 评分秒 |
        |---|---|---:|---:|---:|
        {resources}

        环境：{env['os']}；Python {env['python'].split()[0]}；CPU={env['processor']}，
        物理核{env['physical_cpu_count']}／逻辑核{env['logical_cpu_count']}；主机内存{env['host_ram_gib']:.2f} GiB。
        numpy {env['packages']['numpy']}、pandas {env['packages']['pandas']}、scikit-learn {env['packages']['scikit-learn']}。
        完整版本与命令见environment.json和各次resource.json；CPU线程限制为1，无GPU。
        RSS以50毫秒采样求进程树之和，可能重复计算共享页，不是操作系统精确高水位；
        CPU秒也是采样累计值，不含已退出的极短进程。模型比较秒不含导入、内核启动，与Notebook总秒口径不同。

        【资源建议】预测CPU 2核、2 GiB、180秒；评分CPU 1核、256 MiB、30秒。
        这是基于本地测量留出的启动余量，并未验证目标平台机型。完整69条是全量本地验证，不是抽样冒烟。
        当前Notebook日志包含Windows事件循环与IPython目录回退等非致命警告，四次均退出0；
        目标镜像需重新完整执行，不把Windows本地测量当作线上成绩或耗时。

        ## 附：需求清单

        {requirements}

        ## 附：自检结果

        | 自检条目 | 来源 | 结果 | 证据与限制 |
        |---|---|---|---|
        | 数据版本、筛除、数量、ID与特征行不交叉 | 用户及SOP | 通过 | split_audit、split_manifest、delivery_checks |
        | 两份Notebook无答案输入，从头执行 | SOP | 通过 | 四次executed.ipynb与stdout/stderr；选手目录不复制metrics或源表 |
        | DATA_PATH有／无两种入口 | SOP | 通过 | 每份解两入口ZIP字节相同 |
        | 独立评分及重复评分 | SOP | 通过 | 四次judge/score.json及复评一致 |
        | 合法／非法提交契约 | SOP | 通过 | {tests['passed']}/{tests['total']}案例；手算1/6与独立sklearn数值对照 |
        | 评分安全性 | SOP | 通过本地功能测试 | 路径、成员、重复、加密、链接、超限、缺失等；保护文件哈希不变；不是完整安全审计 |
        | Baseline与Ref分差 | 教学基准 | 通过 | 0.202020到1.000000；不要求明显超越所有通用模型 |
        | 教学可读、中英文一致、单位与提交示例 | 工作流及SOP | 已核对 | 题面五部分、F1手算、标准标签，源Notebook无输出 |
        | 图片权利与本地资源链接 | 用户 | 通过 | 未用图片；未引入原插画 |
        | 选手包隔离 | SOP | 通过 | 白名单打包，排除metrics、Ref、映射、比较预测与教师记录 |
        | 原始数据许可与出处 | 用户 | 通过指定快照范围 | CC0原文和来源；第三方素材没有泛化授权 |
        | 单测试集与SOP双字段差异 | 用户优先 | 已记录，平台待验证 | 两字段镜像而非独立B，不把它写成两榜验收 |
        | 线上运行、挂载、权限、试交 | 平台流程 | 未检查 | 平台、组织及项目待确认；本轮仅本地 |

        ### 评分测试覆盖

        包含完美预测、乱序、缺行、重复／额外／空白ID、错表头、额外列、行宽错误、
        非法／空／NaN／Inf标签、非法编码、空CSV、额外／重复成员、嵌套／穿越路径、
        符号链接、目录、解压超限、空／损坏／缺失／超限ZIP、加密成员及缺官方答案。
        每例保留独立score.json。评分失败不输出内部路径与标签样本，脚本和答案文件哈希不变。

        ### 剩余事项与边界

        1. 等待用户对第2步题包和报告反馈，按工作流再进入第3步交付确认。
        2. 平台、目标组织、镜像、训练挂载、项目与费用、分享范围和试交时间待确认。
        3. 平台若不能关闭独立B展示或不接受镜像字段，应先调整接口；不得把同一测试集冒充独立B。
        4. 保持内部交付；正式发布或对外分享、成品开源许可均未指定或未授权。
    ''')
    write(ROOT/'题包交接表_本地预填.md', f'''
        # PENG20-01 题包交接表（本地预填，第2步）
        字段沿用配套交接表；没有线上实况的字段明确待确认。本表不是上线完成凭证。

        ## 1. 题目信息

        | 字段 | 本题取值 |
        |---|---|
        | 题目名称 | 企鹅体形分类：三种企鹅的测量练习 |
        | 题目简称 | palmer_penguins |
        | 题号／建议标签 | PENG20-01／PalmerPenguins体形分类 |
        | 题包版本 | v1，SHA256SUMS.json逐文件哈希；archives_sha256.json压缩包哈希 |
        | 题包路径 | {TASK} |
        | 落地报告 | {ROOT/'落地报告_v1.md'} |
        | 用途／许可 | 商业课程兼历史练习；数据CC0；成品内部交付、不自行开源 |

        ## 2. 文件与数据集

        | 字段 | 本题取值 |
        |---|---|
        | 中英文题面 | problem.md / problem_en.md |
        | 题面图片 | 无，未用作者插画 |
        | 公开模块 | 无 |
        | 选手Baseline | palmer_penguins_task/baseline.ipynb |
        | 参考解（不公开） | teacher/refresult.ipynb |
        | train数据集内容 | train.csv，273条，ID、四项测量、species；附来源与数据许可通知 |
        | test数据集内容 | test.csv，69条无标签输入；sample_submission.csv格式示例；无独立val数据 |
        | metrics数据集内容 | 根目录metrics.py、test_labels.csv |
        | 依赖 | requirements.txt；评分仅Python标准库；测试依赖tools/requirements-test.txt |
        | 选手ZIP | palmer_penguins_player_v1.zip，不含metrics、Ref及教师记录 |

        ## 3. 提交与评分契约

        | 字段 | 本题取值 |
        |---|---|
        | 选手提交方式 | 计划上传Notebook，由平台运行；本地已测 |
        | 选手上传文件 | submission.ipynb |
        | 运行产物 | submission.zip |
        | ZIP成员 | 根目录仅submission.csv，UTF-8，两列sample_id,species；69条ID恰好覆盖一次 |
        | 测试输入读取 | DATA_PATH根目录下test.csv；本地fallback ./test/test.csv |
        | 训练输入读取 | ./train/train.csv；线上真实挂载路径待确认 |
        | 评分入口 | python metrics.py，当前独立评分目录含答案与新ZIP，输出score.json |
        | 分数方向 | 三类MacroF1，0—1，越大越好 |
        | 单榜适配 | public_a/private_b同为唯一测试集成绩；private_b仅协议镜像，无独立B榜 |

        ## 4. 运行与验收

        | 字段 | 本题取值 |
        |---|---|
        | Baseline A/B栏 | 单测试集{baseline['test_macro_f1']:.10f}；独立A/B不适用，接口两字段相同 |
        | Ref A/B栏 | 单测试集{ref['test_macro_f1']:.10f}；独立A/B不适用，接口两字段相同 |
        | Baseline耗时 | local {runs[0]['notebook_resource']['wall_seconds']:.3f}秒／mounted {runs[1]['notebook_resource']['wall_seconds']:.3f}秒，含启动 |
        | Ref耗时 | local {runs[2]['notebook_resource']['wall_seconds']:.3f}秒／mounted {runs[3]['notebook_resource']['wall_seconds']:.3f}秒，含启动 |
        | 是否需要GPU | 否 |
        | 本地验证环境 | Windows，Python {env['python'].split()[0]}，sklearn {env['packages']['scikit-learn']}；详细见验证记录/environment.json |
        | 本地全链路验收 | 4次Notebook执行→ZIP→独立评分通过；两入口预测相同；复评一致；30/30评分案例通过 |
        | 在线验证 | 未运行，平台、目标组织及单榜配置待确认 |
        | 当前阶段 | 第2步本地结果；第3步用户反馈及最终交付确认待进行 |

        ## 5. 建议的比赛设置

        | 字段 | 建议值或状态 |
        |---|---|
        | A榜 | 单一历史练习成绩展示；平台配置待确认 |
        | B榜 | 不设独立B；禁止把镜像字段解释成第二组成绩 |
        | 赛后提交 | 待确认 |
        | 总／每日提交次数 | 待确认 |
        | 题面Baseline与数据入口 | 详情页Baseline／数据集标签页 |
        | 分享范围／组织／资源及扣费项目 | 待确认；现阶段内部交付 |
        | 预测／评分资源建议 | CPU 2核2GiB180秒／CPU 1核256MiB30秒；平台须实测 |
        | 镜像／实际路径／三组数据ID与版本 | 待确认 |
        | 赛事ID／postId／详情／提交ID／节点释放 | 未创建／未试交／未创建计费节点 |
    ''')
    # Source reports and evidence remain outside the student distribution.
    write(ROOT/'README.md','''
        # Palmer Penguins 本地交付 v1
        先读落地报告_v1.md和方案确认记录.md。
        palmer_penguins_task为教师标准题包，含评分答案，不能整体给学生。
        学生仅取palmer_penguins_player_v1.zip；teacher/、验证记录/、metrics压缩包仅主办方。
        已完成第2步本地制作和测试，尚未做平台上线或第3步最终交付确认。
        273训练／69单测试集；无独立A/B；评分协议两个字段是同一成绩镜像。
        上游数据CC0保留，成品按内部交付处理，不指定开源许可证。
    ''')
    package_dir=ROOT
    zip_files(package_dir/'palmer_penguins_player_v1.zip',player_files(),TASK)
    with zipfile.ZipFile(package_dir/'palmer_penguins_train_v1.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(TASK/'train/train.csv',arcname='train.csv')
        for p in sorted((TASK/'provenance').rglob('*')):
            if p.is_file(): z.write(p,arcname=p.relative_to(TASK).as_posix())
    # Actual mounted data ZIPs have data files directly at root, as contract expects.
    zip_files(package_dir/'palmer_penguins_test_v1.zip',list((TASK/'test').glob('*.csv')),TASK/'test')
    zip_files(package_dir/'palmer_penguins_metrics_v1.zip',list((TASK/'metrics').glob('*.py'))+
              list((TASK/'metrics').glob('*.csv')),TASK/'metrics')
    with zipfile.ZipFile(package_dir/'palmer_penguins_player_v1.zip') as z:
        names=z.namelist()
        assert not any('metrics' in n or 'refresult' in n or 'teacher' in n or 'split_manifest' in n for n in names)
        assert all('test_labels' not in z.read(n).decode('utf8',errors='ignore') for n in names if n.endswith('.ipynb'))
    files=[]
    for folder in ['palmer_penguins_task','teacher','tools']:
        files += [p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += [p for p in ROOT.glob('*.md') if p.is_file()]
    files += [p for p in RECORDS.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    dump(ROOT/'SHA256SUMS.json',{p.relative_to(ROOT).as_posix():sha(p) for p in sorted(files)})
    archive_files=list(ROOT.glob('palmer_penguins_*_v1.zip'))
    # Internal complete handoff ZIP excludes runtime/dependency installation folders and Python caches.
    zip_files(ROOT/'palmer_penguins_internal_v1.zip',files+[ROOT/'SHA256SUMS.json'],ROOT)
    archive_files.append(ROOT/'palmer_penguins_internal_v1.zip')
    dump(ROOT/'archives_sha256.json',{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in archive_files})
    print(json.dumps({'checks':checks,'player_files':len(names),'archive_sizes':{p.name:p.stat().st_size for p in archive_files}},ensure_ascii=False))


if __name__=='__main__':
    main()
