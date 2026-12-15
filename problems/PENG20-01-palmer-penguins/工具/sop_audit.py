"""Audit the supplied SOP snapshot against release ZIPs; never alters task data or models."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import urllib.parse
import zipfile

import nbformat
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
TASK=ROOT/'题包'
CLASSES={'Adelie','Chinstrap','Gentoo'}
FEATURES=['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')


def static_checks(check_execution_sources=True):
    checks=[]
    def checked(identifier,description,evidence):
        checks.append({'id':identifier,'status':'passed','requirement':description,'evidence':evidence})
    required=['problem.md','problem_en.md','baseline.ipynb','requirements.txt','README_delivery.md',
              'contract.json','train/train.csv','test/val.csv','test/test.csv',
              'test/sample_submission_val.csv','test/sample_submission_test.csv',
              'metrics/metrics.py','metrics/val_labels.csv','metrics/test_labels.csv']
    assert all((TASK/n).is_file() for n in required) and (ROOT/'教师材料/refresult.ipynb').is_file()
    checked('files','SOP文件清单与独立参考解','所有要求文件存在；Ref按出题工作流单独存teacher，不复制进选手包。')
    for name,sections in [('problem.md',['一、题目概述','二、数据集','三、任务','四、提交','五、评分']),
                          ('problem_en.md',['Problem Description','Dataset','Mission','Submission','Score'])]:
        text=(TASK/name).read_text(encoding='utf8')
        assert all(s in text for s in sections)
        assert 'sample_id,species' in text and 'submission_val.csv' in text and 'submission_test.csv' in text
        assert ('MacroF1' in text or 'macro F1' in text) and '17' in text and '308' in text
        assert all(s in text for s in ['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g'])
        assert 'DATA_PATH' not in text and '/bohr/' not in text
        for link in re.findall(r'\]\(([^)]+)\)',text):
            assert not link.startswith(('http://','https://')), 'Contest data/Baseline must use platform tabs.'
    checked('bilingual_statement','中英文五部分、单位、输出和评分对齐，题面不出现开发挂载路径','两份题面、字段字典、双CSV提交及MacroF1说明。')
    for path in [TASK/'baseline.ipynb',ROOT/'教师材料/refresult.ipynb']:
        nb=nbformat.read(path,as_version=4);nbformat.validate(nb)
        cells=[c for c in nb.cells if c.cell_type=='code'];code='\n'.join(c.source for c in cells)
        assert all(c.execution_count is None and not c.outputs for c in cells)
        assert all(s not in code for s in ['val_labels.csv','test_labels.csv','source_snapshot','penguins_raw.csv'])
        assert 'DATA_PATH' in code and "'./train/train.csv'" in code and '20261214' in code
        assert 'submission_' in code and 'submission.zip' in code
    checked('notebooks','源Notebook清输出、固定随机种子，合法训练/测试输入与打包','Baseline和Ref均通过Notebook结构及代码输入检查。')
    manifest=pd.read_csv(ROOT/'教师材料/split_manifest.csv')
    raw=pd.read_csv(ROOT/'教师材料/source_snapshot/penguins.csv')
    source_sets={part:set(manifest.loc[manifest.partition==part,'source_csv_data_row']) for part in ['train','val','test']}
    assert [len(source_sets[p]) for p in source_sets]==[308,17,17]
    assert all(source_sets[a].isdisjoint(source_sets[b]) for a,b in [('train','val'),('train','test'),('val','test')])
    assert len(set.union(*source_sets.values()))==342
    assert set(range(1,345))-set.union(*source_sets.values())=={4,272}
    feature_keys={}
    for board in ['train','val','test']:
        frame=pd.read_csv(TASK/('train' if board=='train' else 'test')/f'{board}.csv')
        assert list(frame)==['sample_id']+FEATURES+(['species'] if board=='train' else [])
        assert frame.sample_id.is_unique and not frame[FEATURES].isna().any().any()
        source=manifest[manifest.partition==board].set_index('sample_id').loc[frame.sample_id]
        expected=raw.iloc[(source.source_csv_data_row-1).tolist()].reset_index(drop=True)
        pd.testing.assert_frame_equal(frame[FEATURES],expected[FEATURES],check_dtype=False)
        truth=frame if board=='train' else pd.read_csv(TASK/'metrics'/f'{board}_labels.csv')
        expected_labels=source.species.to_dict();actual=truth.set_index('sample_id').species.to_dict()
        assert actual==expected_labels and set(actual.values())==CLASSES
        feature_keys[board]=set(map(tuple,frame[FEATURES].values))
    assert all(feature_keys[a].isdisjoint(feature_keys[b]) for a,b in [('train','val'),('train','test'),('val','test')])
    checked('partition','训练/A/B数量、ID、源行和特征键无交叉，输入与真值对齐','308/17/17，342条完整覆盖；只排除数据行4、272。')
    c=json.loads((TASK/'contract.json').read_text(encoding='utf8'))
    assert c['zip_members']==['submission_val.csv','submission_test.csv'] and c['independent_boards']
    assert c['columns']==['sample_id','species'] and c['metric']=='MacroF1'
    assert c['max_archive_bytes']==131072 and c['max_member_bytes']==65536
    checked('contract','双榜文件、字段、标签、指标、分数方向及大小限制契约','contract.json与题面、Notebook和评分器一致。')
    for name in ['cover_zh_1920x1080.png','cover_en_1920x1080.png']:
        p=TASK/'fig'/name;b=p.read_bytes()
        assert b[:8]==b'\x89PNG\r\n\x1a\n' and (int.from_bytes(b[16:20],'big'),int.from_bytes(b[20:24],'big'))==(1920,1080)
        assert len(b)<5_000_000
    cover_meta=json.loads((TASK/'fig/cover_generation.json').read_text(encoding='utf8'))
    assert cover_meta['original_author_illustrations_used'] is False
    checked('covers','中英文封面16:9、1920×1080、PNG、≤5 MB，未用原作者插画','fig两版PNG、cover_validation.json和cover_generation.json。')
    sources=json.loads((TASK/'provenance/source_manifest.json').read_text(encoding='utf8'))
    for item in sources['files']:
        assert sha(ROOT/'教师材料/source_snapshot'/item['file'])==item['sha256']
    assert 'CC0' in (TASK/'provenance/UPSTREAM_DESCRIPTION.txt').read_text(encoding='utf8')
    notice=(TASK/'provenance/SOURCES.md').read_text(encoding='utf8')
    assert all(s in notice for s in ['Gorman','Palmer','10.1371/journal.pone.0090081','10.6073/pasta/'])
    checked('provenance','来源版本、CC0及原作者/观测项目引用，素材权利分开记录','指定数据快照四文件SHA256一致；无预训练权重或原作者插画。')
    # Preserve original evidence, but verify it still describes the current executable sources.
    records=json.loads((ROOT/'验证记录/notebook_runs.json').read_text(encoding='utf8'))
    assert len(records)==4 and all(r['score']['status'] for r in records)
    for r in records:
        directory=ROOT/'验证记录'/r['solution']/r['mode']
        for name in ['metrics.py','val_labels.csv','test_labels.csv']:
            assert (directory/'judge'/name).read_bytes()==(TASK/'metrics'/name).read_bytes()
        if check_execution_sources:
            source=TASK/'baseline.ipynb' if r['solution']=='baseline' else ROOT/'教师材料/refresult.ipynb'
            assert (directory/'player/submission.ipynb').read_bytes()==source.read_bytes()
    if check_execution_sources:
        checked('historical_execution','四次真实执行、评分源和当前源文件一致','四次Notebook/评分输入对照，不复用旧数据版本的成绩。')
    scorecases=json.loads((ROOT/'验证记录/scorer_tests.json').read_text(encoding='utf8'))
    required_cases={'A_changed_B_unchanged','B_changed_A_unchanged','missing_A_member','missing_B_member',
                    'duplicate_member','path_traversal','symlink','encrypted_member','nan_prediction','inf_prediction'}
    assert scorecases['passed']==scorecases['total']==39
    assert required_cases.issubset({x['case'] for x in scorecases['cases']})
    checked('judge_cases','合法复评、坏包、非法字段/ID/标签与A/B独立性证据','当前39项案例记录齐全；本次另做最终ZIP复跑。')
    for archive_name in ['palmer_penguins_player_v2.zip','palmer_penguins_train_v2.zip',
                         'palmer_penguins_test_v2.zip','palmer_penguins_metrics_v2.zip','palmer_penguins_internal_v2.zip']:
        with zipfile.ZipFile(ROOT/'上传包'/archive_name) as z:
            assert z.testzip() is None
            for info in z.infolist():
                assert not Path(info.filename).is_absolute() and '..' not in Path(info.filename).parts
            if 'player' in archive_name:
                assert not any(n.startswith(('metrics/','teacher/','教师材料/')) or 'refresult' in n for n in z.namelist())
                for n in ['problem.md','problem_en.md','baseline.ipynb','train/train.csv','test/val.csv','test/test.csv',
                          'fig/cover_zh_1920x1080.png','fig/cover_en_1920x1080.png']:
                    assert z.read(n)==(TASK/n).read_bytes()
            if 'metrics' in archive_name:assert set(z.namelist())=={'metrics.py','val_labels.csv','test_labels.csv'}
            if 'test_' in archive_name:assert set(z.namelist())=={'val.csv','test.csv','sample_submission_val.csv','sample_submission_test.csv'}
            if 'internal' in archive_name:assert z.read('教师材料/refresult.ipynb')==(ROOT/'教师材料/refresult.ipynb').read_bytes()
    checked('release_archives','最终发布ZIP可读、根目录正确、选手材料与Ref/评分答案分离','检查实际5个ZIP，逐字节对照执行输入、封面及Ref。')
    broken=[]
    docs=list(ROOT.glob('*.md'))+list((ROOT/'报告').glob('*.md'))+[TASK/'problem.md',TASK/'problem_en.md',TASK/'fig/README.md']
    for doc in docs:
        for link in re.findall(r'\]\(([^)]+)\)',doc.read_text(encoding='utf8')):
            link=link.strip('<>')
            if not link.startswith(('http://','https://')) and not (doc.parent/urllib.parse.unquote(link)).exists():
                broken.append([str(doc.relative_to(ROOT)),link])
    assert not broken,broken
    checked('local_links','文档及图片链接存在','本地所有交付根Markdown、题面及fig说明的相对链接通过。')
    hashes=json.loads((ROOT/'SHA256SUMS.json').read_text(encoding='utf8'))
    assert all(sha(ROOT/n)==expected for n,expected in hashes.items())
    bundles=json.loads((ROOT/'上传包/archives_sha256.json').read_text(encoding='utf8'))
    assert all(sha(ROOT/'上传包'/n)==v['sha256'] and (ROOT/'上传包'/n).stat().st_size==v['bytes'] for n,v in bundles.items())
    checked('hashes','逐文件与ZIP大小/哈希一致','SHA256SUMS.json与archives_sha256.json匹配当前文件。')
    return checks


def extract_selected(archive_path,destination,accept):
    with zipfile.ZipFile(archive_path) as z:
        for info in z.infolist():
            name=info.filename
            if not accept(name):continue
            target=(destination/name).resolve()
            assert target.is_relative_to(destination.resolve()) and '..' not in Path(name).parts
            assert stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG)
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(z.read(info))


def runtime_checks(refresh_canonical=False):
    spec=importlib.util.spec_from_file_location('sop_existing_verify',ROOT/'工具/verify.py')
    verify=importlib.util.module_from_spec(spec);spec.loader.exec_module(verify)
    parent=ROOT.parents[2]/'工具环境/测试运行';parent.mkdir(parents=True,exist_ok=True)
    result={}
    # The resolved temporary root is verified before its recursive automatic cleanup.
    with tempfile.TemporaryDirectory(prefix='penguins-sop-',dir=parent) as temporary:
        scratch=Path(temporary).resolve();assert scratch.is_relative_to(parent.resolve())
        task=scratch/'task';teacher=scratch/'教师材料'
        extract_selected(ROOT/'上传包/palmer_penguins_player_v2.zip',task,
                         lambda n:n=='baseline.ipynb' or n.startswith(('train/','test/')))
        extract_selected(ROOT/'上传包/palmer_penguins_internal_v2.zip',scratch,lambda n:n=='教师材料/refresult.ipynb')
        extract_selected(ROOT/'上传包/palmer_penguins_metrics_v2.zip',task/'metrics',lambda n:True)
        verify.ROOT=scratch;verify.TASK=task;verify.RECORDS=scratch/'runs';verify.RECORDS.mkdir()
        for key in ['JUPYTER_RUNTIME_DIR','JUPYTER_CONFIG_DIR','IPYTHONDIR','JUPYTER_DATA_DIR']:
            path=scratch/key;path.mkdir();verify.ENV[key]=str(path)
        runs=verify.notebook_runs()
        compact=[]
        for run in runs:
            folder=verify.RECORDS/run['solution']/run['mode']
            archive=folder/'player/submission.zip'
            original=ROOT/'验证记录'/run['solution']/run['mode']/'player/submission.zip'
            assert archive.read_bytes()==original.read_bytes()
            compact.append({'solution':run['solution'],'mode':run['mode'],'score':run['score'],
                'submission_sha256':sha(archive),'same_as_canonical_submission':True,
                'notebook_wall_seconds':run['notebook_resource']['wall_seconds'],
                'notebook_sampled_peak_tree_rss_mib':run['notebook_resource']['sampled_peak_tree_rss_mib'],
                'judge_wall_seconds':run['scorer_resource']['wall_seconds'],
                'executed_command':run['notebook_resource']['command'],
                'notebook_stdout':(folder/'player/stdout.log').read_text(encoding='utf8'),
                'notebook_stderr':(folder/'player/stderr.log').read_text(encoding='utf8')})
        count=verify.contract_tests();assert count==39
        previews=[]
        for solution,source in [('baseline',task/'baseline.ipynb'),('reference',teacher/'refresult.ipynb')]:
            directory=scratch/f'train-only-{solution}';directory.mkdir()
            shutil.copytree(task/'train',directory/'train')
            nb=nbformat.read(source,as_version=4)
            # Markdown + setup + model cells, intentionally without the inference cell.
            nb.cells=nb.cells[:3]
            assert 'evaluation =' not in '\n'.join(c.source for c in nb.cells)
            nbformat.write(nb,directory/'training_preview.ipynb')
            env=verify.ENV.copy();env.pop('DATA_PATH',None)
            resource=verify.measured([sys.executable,'-m','nbconvert','--to','notebook','--execute','training_preview.ipynb',
                '--ExecutePreprocessor.kernel_name=python3','--ExecutePreprocessor.timeout=180','--output','executed.ipynb'],directory,env)
            assert resource['returncode']==0,(directory/'stderr.log').read_text(encoding='utf8')
            assert not (directory/'test').exists() and not (directory/'submission.zip').exists()
            previews.append({'solution':solution,'status':'passed','only_train_mounted':True,
                             'wall_seconds':resource['wall_seconds'],'fake_submission_created':False})
        readonly=[]
        for solution in ['baseline','reference']:
            destination=scratch/f'readonly-{solution}';shutil.copytree(task/'metrics',destination)
            for file in list(destination.iterdir()):
                if file.is_file():file.chmod(stat.S_IREAD)
            files=[p for p in destination.iterdir() if p.is_file()]
            protected={p.name:sha(p) for p in files}
            shutil.copyfile(verify.RECORDS/solution/'local/player/submission.zip',destination/'submission.zip')
            try:
                score=verify.judge(destination)
                assert score['status']
                assert all(sha(destination/n)==digest for n,digest in protected.items())
                readonly.append({'solution':solution,'status':'passed','score':score,
                                 'script_and_label_bytes_unchanged':True,
                                 'scope':'Windows read-only file attribute; not a proof of online sandbox isolation'})
            finally:
                for p in files:p.chmod(stat.S_IREAD|stat.S_IWRITE)
        judge_spec=importlib.util.spec_from_file_location('sop_judge',task/'metrics/metrics.py')
        judge=importlib.util.module_from_spec(judge_spec);judge_spec.loader.exec_module(judge)
        assert judge.calculate({'x':'Adelie'},{'x':'Adelie'})==1/3
        if refresh_canonical:
            # Promote only after every release-ZIP, preview and read-only check has succeeded.
            canonical=ROOT/'验证记录'
            for folder in ['baseline','reference','scorer_cases']:
                shutil.copytree(verify.RECORDS/folder,canonical/folder,dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
            for filename in ['notebook_runs.json','scorer_tests.json']:
                shutil.copyfile(verify.RECORDS/filename,canonical/filename)
            environment=json.loads((canonical/'environment.json').read_text(encoding='utf8'))
            environment['audit_rerun_date']='2026-12-15'
            environment['note']='Re-executed current release ZIPs after deferring A/B loading until inference.'
            dump(canonical/'environment.json',environment)
        result={'notebook_runs':compact,'judge_cases_passed':count,'judge_cases_total':count,
                'train_only_previews':previews,'canonical_records_refreshed':refresh_canonical,
                'readonly_judges':readonly,'fixed_three_class_zero_denominator_example':1/3,
                'temporary_duplicate_inputs_removed_on_completion':True,
                'training_data_model_settings_and_predictions_changed':False}
    return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--static-only',action='store_true')
    parser.add_argument('--refresh-canonical',action='store_true',help='Promote successful current-source runs to canonical records.')
    args=parser.parse_args()
    checks=static_checks(check_execution_sources=not args.refresh_canonical)
    output=ROOT/'验证记录/SOP复核结果.json'
    if args.static_only:
        existing=json.loads(output.read_text(encoding='utf8')) if output.exists() else {}
        existing['static_checks']=checks;dump(output,existing)
        print(json.dumps({'static_checks_passed':len(checks),'runtime_repeated':False},ensure_ascii=False));return
    runtime=runtime_checks(refresh_canonical=args.refresh_canonical)
    if args.refresh_canonical:
        # Recheck promoted source matching and rebuild hashes in the final packaging step.
        checks=[c for c in checks if c['id']!='historical_execution']
        checks.append({'id':'historical_execution','status':'passed','requirement':'当前Notebook与新的完整执行记录一致',
                       'evidence':'所有运行和新增检查成功后更新canonical记录；数据和预测保持一致。'})
    result={'audit_date':'2026-12-15','basis':'User-supplied SOP snapshot V4.0; online master not independently read.',
            'static_checks':checks,'runtime_checks':runtime,
            'online_validation':'not_run; organization, platform, projects, permissions and authorization pending'}
    dump(output,result)
    print(json.dumps({'static_checks_passed':len(checks),'release_ZIP_notebook_runs':4,
        'judge_cases_passed':39,'readonly_judge_runs':2,'train_only_previews':2,
        'canonical_submissions_unchanged':True},ensure_ascii=False))


if __name__=='__main__':
    main()
