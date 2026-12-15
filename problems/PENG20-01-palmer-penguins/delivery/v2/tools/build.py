"""Build the approved 90/5/5 teaching task from the inspected local CC0 snapshot."""
from pathlib import Path
import collections
import hashlib
import json
import shutil
import textwrap

import nbformat
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT.parent
TASK = ROOT / 'palmer_penguins_task'
TEACHER = ROOT / 'teacher'
SOURCE = TEACHER / 'source_snapshot'
if not SOURCE.is_dir():
    SOURCE = WORK / 'PalmerPenguins_第1步诊断与方案' / '核查证据'
FEATURES = ['bill_length_mm', 'bill_depth_mm', 'flipper_length_mm', 'body_mass_g']
SEED = 20261214


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(value).strip() + '\n', encoding='utf-8')


def dump(path, value):
    write(path, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False))


def notebook(path, title, model_code):
    setup = '''
import os, json, time, zipfile
from pathlib import Path
import pandas as pd
from sklearn.model_selection import StratifiedKFold

started = time.perf_counter()
FEATURES = ['bill_length_mm', 'bill_depth_mm', 'flipper_length_mm', 'body_mass_g']
CLASSES = ['Adelie', 'Chinstrap', 'Gentoo']
SEED = 20261214
train = pd.read_csv(Path('./train/train.csv'))
assert len(train) == 308 and train['sample_id'].is_unique
assert not train[FEATURES].isna().any().any()
assert set(train['species']) == set(CLASSES)
X, y = train[FEATURES], train['species']
'''
    output = '''
test_root = Path(os.environ.get('DATA_PATH') or './test')
if not all((test_root / f'{board}.csv').is_file() for board in ['val', 'test']):
    raise FileNotFoundError('A/B inference requires val.csv and test.csv. Mount DATA_PATH or provide ./test; training cells can run with train only.')
evaluation = {board: pd.read_csv(test_root / f'{board}.csv') for board in ['val', 'test']}
assert all(len(frame) == 17 and frame['sample_id'].is_unique for frame in evaluation.values())
id_sets = [set(train['sample_id'])] + [set(frame['sample_id']) for frame in evaluation.values()]
assert all(id_sets[i].isdisjoint(id_sets[j]) for i in range(3) for j in range(i+1, 3))
assert all(not frame[FEATURES].isna().any().any() for frame in evaluation.values())

# ZIP metadata is fixed so identical predictions produce identical artifacts.
with zipfile.ZipFile('submission.zip', 'w') as archive:
    for board, frame in evaluation.items():
        predictions = model.predict(frame[FEATURES])
        submission = pd.DataFrame({'sample_id': frame['sample_id'], 'species': predictions})
        assert len(submission) == 17 and submission['sample_id'].is_unique
        assert set(submission['species']).issubset(CLASSES)
        payload = submission.to_csv(index=False, lineterminator='\\n').encode('utf-8')
        member = zipfile.ZipInfo(f'submission_{board}.csv', date_time=(2026, 1, 1, 0, 0, 0))
        member.compress_type = zipfile.ZIP_DEFLATED
        member.create_system = 3
        member.external_attr = 0o100644 << 16
        archive.writestr(member, payload)
print(json.dumps({'rows': {board: len(frame) for board, frame in evaluation.items()}, 'elapsed_seconds': time.perf_counter()-started,
                  'output': 'submission.zip'}, ensure_ascii=False))
'''
    nb = nbformat.v4.new_notebook(cells=[
        nbformat.v4.new_markdown_cell(title + '\n\n仅挂载train时可先运行前两个训练代码单元；推理单元需要A/B输入。'),
        nbformat.v4.new_code_cell(textwrap.dedent(setup).strip()),
        nbformat.v4.new_code_cell(textwrap.dedent(model_code).strip()),
        nbformat.v4.new_code_cell(textwrap.dedent(output).strip()),
    ], metadata={'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
                 'language_info': {'name': 'python', 'version': '3.10'}})
    path.parent.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, path)


def main():
    for folder in [TASK/'train', TASK/'test', TASK/'metrics', TASK/'fig', TASK/'provenance', TEACHER]:
        folder.mkdir(parents=True, exist_ok=True)
    expected = 'f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93'
    assert hashlib.sha256((SOURCE/'penguins.csv').read_bytes()).hexdigest() == expected
    original = pd.read_csv(SOURCE/'penguins.csv')
    original['source_csv_data_row'] = range(1, len(original)+1)
    complete = original.dropna(subset=FEATURES).copy()
    # 342 * (0.90, 0.05, 0.05) = (307.8, 17.1, 17.1).
    # Largest-remainder integer allocation gives (308, 17, 17), without duplicating rows.
    train_idx, held_idx = train_test_split(complete.index, train_size=308, test_size=34,
                                         random_state=SEED, stratify=complete['species'])
    val_idx, test_idx = train_test_split(held_idx, train_size=17, test_size=17,
                                       random_state=SEED, stratify=complete.loc[held_idx, 'species'])
    # Lock this partition before any model evaluation; never search seeds using holdout scores.
    split = {}
    for name, idx in [('train', train_idx), ('val', val_idx), ('test', test_idx)]:
        frame = complete.loc[idx].copy().reset_index(drop=True)
        frame.insert(0, 'sample_id', [f'{name}_{i:04d}' for i in range(1,len(frame)+1)])
        split[name] = frame
        columns = ['sample_id'] + FEATURES + (['species'] if name == 'train' else [])
        directory = TASK/'train' if name == 'train' else TASK/'test'
        frame[columns].to_csv(directory/f'{name}.csv',index=False,lineterminator='\n')
    for board in ['val', 'test']:
        labels = split[board][['sample_id','species']]
        labels.to_csv(TASK/'metrics'/f'{board}_labels.csv',index=False,lineterminator='\n')
        sample = labels.copy(); sample['species'] = 'Adelie'
        sample.to_csv(TASK/'test'/f'sample_submission_{board}.csv',index=False,lineterminator='\n')
    manifest = pd.concat([f.assign(partition=n) for n,f in split.items()])
    manifest[['sample_id','partition','source_csv_data_row','species']].to_csv(
        TEACHER/'split_manifest.csv',index=False,lineterminator='\n')
    dump(TEACHER/'split_audit.json', {
        'seed':SEED, 'source_rows':len(original), 'complete_rows':len(complete),
        'excluded_source_data_rows':original.loc[~original.index.isin(complete.index),'source_csv_data_row'].tolist(),
        'counts':{n:dict(collections.Counter(f['species'])) for n,f in split.items()},
        'requested_proportions':{'train':0.90,'val':0.05,'test':0.05},
        'actual_proportions':{name:len(frame)/len(complete) for name,frame in split.items()},
        'allocation':'largest remainder: 308 / 17 / 17',
        'source_rows_disjoint':all(set(a).isdisjoint(b) for a,b in [(train_idx,val_idx),(train_idx,test_idx),(val_idx,test_idx)]),
        'four_feature_keys_unique':not complete.duplicated(FEATURES).any(),
        'holdout_is_public_historical_data':True,
        'independent_b_set':True,
    })
    for src,dst in [('LICENSE.md','DATA_CC0_1.0.txt'),('DESCRIPTION.txt','UPSTREAM_DESCRIPTION.txt'),
                    ('来源清单.json','source_manifest.json')]:
        shutil.copyfile(SOURCE/src,TASK/'provenance'/dst)
    write(TASK/'provenance/SOURCES.md', '''
        # Data provenance and third-party notices
        Public historical teaching exercise. No license is assigned here to the newly authored task or code.
        The bundled upstream data is released under CC0 1.0; see DATA_CC0_1.0.txt.
        No upstream illustrations or pretrained weights are included.

        - Official package: https://allisonhorst.github.io/palmerpenguins/
        - Source CSV: https://github.com/allisonhorst/palmerpenguins/tree/main/inst/extdata
        - Horst AM, Hill AP, Gorman KB (2020). palmerpenguins. https://doi.org/10.5281/zenodo.3960218
        - Gorman KB, Williams TD, Fraser WR (2014). Ecological Sexual Dimorphism and Environmental
          Variability within a Community of Antarctic Penguins (Genus Pygoscelis).
          PLoS ONE 9(3): e90081. https://doi.org/10.1371/journal.pone.0090081
        - Palmer Station Antarctica LTER and K. Gorman (2020), Adélie observations, version 5:
          https://doi.org/10.6073/pasta/98b16d7d563f265cb52372c8ca99e60f
        - Palmer Station Antarctica LTER and K. Gorman (2020), Gentoo observations, version 5:
          https://doi.org/10.6073/pasta/7fca67fb28d56ee2ffa3d9370ebda689
        - Palmer Station Antarctica LTER and K. Gorman (2020), Chinstrap observations, version 6:
          https://doi.org/10.6073/pasta/c14dfcfada8ea13a17536e73eb6fbe9e

        Data were collected and made available by Dr. Kristen Gorman and the Palmer Station
        Long Term Ecological Research Program, a member of the US LTER Network.
        The inspected CSV snapshot is identified by SHA256 in source_manifest.json; main is a
        floating branch and no upstream commit SHA was captured. The task uses the exact inspected bytes.
        No claim of author endorsement is made. EDI citations acknowledge original observations;
        this task uses the CC0 package snapshot, not a newly downloaded EDI dataset.
    ''')
    write(TASK/'requirements.txt','numpy==2.1.2\npandas==2.3.3\nscikit-learn==1.7.2\nscipy==1.14.1\njoblib==1.5.3\nthreadpoolctl==3.6.0')
    write(ROOT/'tools/requirements-test.txt','nbconvert==7.17.2\nnbformat==5.11.1\nnbclient==0.11.0\nipykernel==7.3.0\npsutil==7.2.2')
    notebook(TASK/'baseline.ipynb', '''# 企鹅体形分类：Baseline
这是完整提交模板：读取训练数据、建立多数类基线、预测并生成 submission.zip。
它用于认识类别不均衡和完成提交流程，不代表合理分类器的效果上限。
请从当前工作目录运行，训练文件放在 train/；测试输入支持 DATA_PATH。
数据来自公开历史数据，标签在互联网上可查。本练习的学习目标是训练模型和分析误差。''', '''
from sklearn.dummy import DummyClassifier
model = DummyClassifier(strategy='most_frequent')
model.fit(X, y)
print('Training majority class:', model.classes_[model.class_prior_.argmax()])
''')
    notebook(TEACHER/'refresult.ipynb', '''# 教师参考解：标准化与逻辑回归
只用308条训练数据做5折分层交叉验证，按宏平均F1选择正则强度。
标准化位于Pipeline内部，逐折仅拟合该折训练部分。A/B各17条记录，不用于本参考解调参。
本Notebook单独保管；执行时复制为选手工作目录的 submission.ipynb。
不读取评分目录、来源行号或完整原始数据。''', '''
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV

pipeline = Pipeline([('scale', StandardScaler()),
                     ('clf', LogisticRegression(max_iter=2000, random_state=SEED))])
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
search = GridSearchCV(pipeline, {'clf__C':[0.1,1.0,10.0,100.0]}, scoring='f1_macro',
                      cv=cv, n_jobs=1, refit=True, error_score='raise')
search.fit(X, y)
model = search.best_estimator_
print(json.dumps({'best_params':search.best_params_, 'cv_macro_f1':search.best_score_,
                  'cv_candidates': [{'C':float(c), 'mean':float(m), 'std':float(s)}
                    for c,m,s in zip(search.cv_results_['param_clf__C'],
                                     search.cv_results_['mean_test_score'],
                                     search.cv_results_['std_test_score'])]}))
''')
    contract = {
        'task_id':'PENG20-01', 'short_name':'palmer_penguins', 'version':'v2',
        'purpose':['commercial_course','historical_practice'], 'distribution':'public_github_user_authorized',
        'new_work_open_source_license':'not_assigned', 'train_rows':308,'val_rows':17,'test_rows':17,
        'split_proportions_requested':{'train':0.90,'val':0.05,'test':0.05},
        'split_integer_allocation':'largest remainder; train=308, A=17, B=17',
        'independent_boards':True,
        'features':FEATURES, 'target':'species','classes':['Adelie','Chinstrap','Gentoo'],
        'split_seed':SEED,'cv':{'folds':5,'stratified':True,'shuffle':True,'seed':SEED,'scope':'train_only'},
        'submission_notebook':'submission.ipynb','output':'submission.zip',
        'zip_members':['submission_val.csv','submission_test.csv'],'columns':['sample_id','species'],
        'test_path_env':'DATA_PATH','test_path_fallback':'./test',
        'metric':'MacroF1','metric_range':[0,1],'direction':'higher_is_better',
        'score_command':'python metrics.py','score_output':'score.json',
        'score_fields':{'public_a':'A / val: MacroF1 on 17 independent records',
                        'private_b':'B / test: MacroF1 on 17 other independent records'},
        'label_files':['val_labels.csv','test_labels.csv'],
        'test_input_files':['val.csv','test.csv'],
        'board_aggregation':'separate; no averaging, weighting, or mirroring',
        'max_archive_bytes':131072,'max_member_bytes':65536,
        'invalid_submission':'status=false, numeric score fields zero, exit code 1',
        'gpu_required':False,'provisional_limits':{'cpu_cores':2,'ram_gib':2,'notebook_seconds':180,'scoring_seconds':30},
        'online_validation':'not_run','organization':'pending','platform':'pending',
    }
    dump(TASK/'contract.json', contract)
    write(TASK/'fig/README.md', '# 原创赛事封面\n\n本题已准备两份独立可上传的封面，均为1920×1080、16:9、PNG，文件各小于5 MB：\n\n- [中文版：cover_zh_1920x1080.png](cover_zh_1920x1080.png)\n- [英文版：cover_en_1920x1080.png](cover_en_1920x1080.png)\n\n采用内置image_gen生成原创南极企鹅画面与文字；英文版在同一原创画面上本地化标题并调整间距。未提供或复用Allison Horst原作者插画、贴纸、测量图或第三方照片。\n\n这是AI生成的课程封面，不是野外实拍或用于读数的精密测量图。仅作题目识别和赛事封面；正式输入、单位与评分以题面及CSV为准。中英文分别用于平台对应语言的基础配置封面上传，不要求题面正文重复嵌入。\n\nimage_gen原始输出为1672×941，按明确要求用tools/export_covers.ps1做等比缩放及居中比例校正，导出精确1920×1080；没有在工具外重画或更改语义内容。\n\n最终提示词及生成方式见[cover_generation.json](cover_generation.json)，尺寸、字节数、源图和成品SHA256见[cover_validation.json](cover_validation.json)。未自行给成品添加开源许可证，沿用项目已有发布约定。\n')
    print(json.dumps({'train':308,'val':17,'test':17,'split_audit':json.loads((TEACHER/'split_audit.json').read_text(encoding='utf8'))},ensure_ascii=False))


if __name__ == '__main__':
    main()
