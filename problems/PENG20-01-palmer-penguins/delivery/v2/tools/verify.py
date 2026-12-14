"""SOP clean-directory notebook execution, mounted-path check, and judge contract tests."""
from pathlib import Path
import argparse
import csv
import hashlib
import importlib.metadata as metadata
import importlib.util
import io
import json
import math
import os
import platform
import shutil
import stat
import struct
import subprocess
import sys
import time
import warnings
import zipfile

import psutil
from sklearn.metrics import f1_score

ROOT=Path(__file__).resolve().parents[1]
TASK=ROOT/'palmer_penguins_task'
RECORDS=ROOT/'验证记录'
ENV=os.environ.copy()
ENV.update({'OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1',
            'NUMEXPR_NUM_THREADS':'1','PYTHONIOENCODING':'utf-8'})
for key,folder in [('JUPYTER_RUNTIME_DIR','runtime'),('JUPYTER_CONFIG_DIR','jupyter_config'),
                   ('IPYTHONDIR','ipython'),('JUPYTER_DATA_DIR','jupyter_data')]:
    ENV[key]=str(ROOT/'local_runtime'/folder)


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')


def measured(command,cwd,env=ENV,timeout=180):
    cwd.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter(); peak=0; cpu={}
    with (cwd/'stdout.log').open('w',encoding='utf8') as out,(cwd/'stderr.log').open('w',encoding='utf8') as err:
        process=subprocess.Popen(command,cwd=cwd,env=env,stdout=out,stderr=err)
        parent=psutil.Process(process.pid)
        while process.poll() is None:
            if time.perf_counter()-started>timeout:
                for child in parent.children(recursive=True):
                    try: child.kill()
                    except psutil.Error: pass
                process.kill(); raise TimeoutError(command)
            processes=[]
            try: processes=[parent]+parent.children(recursive=True)
            except psutil.Error: pass
            total=0
            for proc in processes:
                try:
                    total+=proc.memory_info().rss
                    times=proc.cpu_times(); cpu[proc.pid]=times.user+times.system
                except psutil.Error: pass
            peak=max(peak,total); time.sleep(0.05)
        code=process.wait()
    record={'command':command,'cwd':str(cwd),'returncode':code,
            'wall_seconds':time.perf_counter()-started,'sampled_peak_tree_rss_mib':peak/2**20,
            'sampled_tree_cpu_seconds':sum(cpu.values()),'sample_interval_seconds':0.05}
    dump(cwd/'resource.json',record)
    return record


def judge(directory):
    p=subprocess.run([sys.executable,'metrics.py'],cwd=directory,env=ENV,capture_output=True,text=True,timeout=30)
    value=json.loads((directory/'score.json').read_text(encoding='utf8'))
    assert (p.returncode==0)==value['status']
    assert set(value)=={'status','score','msg'}
    for key,detail in [('public_a','public_detail'),('private_b','private_detail')]:
        assert math.isfinite(value['score'][key]) and 0 <= value['score'][key] <= 1
        assert value['score'][detail]['MacroF1']==value['score'][key]
    return value


def csv_bytes(rows,header=('sample_id','species')):
    stream=io.StringIO(newline=''); writer=csv.writer(stream,lineterminator='\n')
    writer.writerow(header); writer.writerows(rows)
    return stream.getvalue().encode('utf8')


def make_zip(path,entries):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore',UserWarning)
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            for name,payload,mode in entries:
                info=zipfile.ZipInfo(name); info.create_system=3; info.external_attr=mode<<16
                info.compress_type=zipfile.ZIP_DEFLATED; z.writestr(info,payload)


def notebook_runs():
    results=[]
    for solution,source in [('baseline',TASK/'baseline.ipynb'),('reference',ROOT/'teacher/refresult.ipynb')]:
        artifacts=[]
        for mode in ['local','mounted']:
            base=RECORDS/solution/mode
            player=base/'player'; player.mkdir(parents=True,exist_ok=False)
            shutil.copyfile(source,player/'submission.ipynb'); shutil.copytree(TASK/'train',player/'train')
            env=ENV.copy(); env.pop('DATA_PATH',None)
            if mode=='local': shutil.copytree(TASK/'test',player/'test')
            else:
                mount=base/'mounted_test'; shutil.copytree(TASK/'test',mount)
                env['DATA_PATH']=str(mount)
            assert not (player/'metrics').exists() and not (player/'refresult.ipynb').exists()
            run=measured([sys.executable,'-m','nbconvert','--to','notebook','--execute','submission.ipynb',
                          '--ExecutePreprocessor.kernel_name=python3','--ExecutePreprocessor.timeout=180',
                          '--output','executed.ipynb'],player,env)
            if run['returncode']:
                raise RuntimeError((player/'stderr.log').read_text(encoding='utf8'))
            assert (player/'submission.zip').is_file()
            judging=base/'judge'; shutil.copytree(TASK/'metrics',judging)
            shutil.copyfile(player/'submission.zip',judging/'submission.zip')
            jr=measured([sys.executable,'metrics.py'],judging,timeout=30)
            assert jr['returncode']==0
            first=json.loads((judging/'score.json').read_text(encoding='utf8')); assert first['status']
            again=judge(judging); assert first==again
            artifacts.append((player/'submission.zip').read_bytes())
            results.append({'solution':solution,'mode':mode,'notebook_resource':run,'scorer_resource':jr,'score':first})
        assert artifacts[0]==artifacts[1],f'{solution}: mounted/local predictions differ'
    dump(RECORDS/'notebook_runs.json',results)
    return results


def contract_tests():
    spec=importlib.util.spec_from_file_location('judge_under_test',TASK/'metrics/metrics.py')
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    labels=module.load_labels(TASK/'metrics/val_labels.csv'); rows=list(labels.items())
    labels_b=module.load_labels(TASK/'metrics/test_labels.csv'); rows_b=list(labels_b.items())
    # Independent metric oracle, including a hand-computable balanced example and zero denominators.
    tiny={'a':'Adelie','b':'Chinstrap','c':'Gentoo'}
    assert module.calculate(tiny,{'a':'Adelie','b':'Adelie','c':'Adelie'})==1/6
    oracle=[]
    for shift in range(3):
        pred={k:module.CLASSES[(i+shift)%3] for i,k in enumerate(labels)}
        expected=f1_score(list(labels.values()),list(pred.values()),labels=list(module.CLASSES),average='macro',zero_division=0)
        assert abs(module.calculate(labels,pred)-expected)<1e-14; oracle.append(float(expected))
    ordinary=0o100644
    valid=csv_bytes(rows)
    valid_b=csv_bytes(rows_b)
    cases=[('perfect',valid,True),('shuffled',csv_bytes(rows[::-1]),True),
           ('missing_row',csv_bytes(rows[:-1]),False),('duplicate_id',csv_bytes(rows+[rows[0]]),False),
           ('unknown_id',csv_bytes(rows[:-1]+[('unknown',rows[-1][1])]),False),
           ('wrong_header',csv_bytes(rows,('species','sample_id')),False),
           ('extra_column',csv_bytes([(k,v,'x') for k,v in rows],('sample_id','species','extra')),False),
           ('ragged_extra_field',csv_bytes([(k,v,'x') for k,v in rows]),False),
           ('ragged_missing_field',csv_bytes([(k,) for k,v in rows]),False),
           ('empty_id',csv_bytes([('',rows[0][1])]+rows[1:]),False),
           ('id_whitespace',csv_bytes([(' '+rows[0][0],rows[0][1])]+rows[1:]),False),
           ('invalid_class',csv_bytes([(rows[0][0],'Penguin')]+rows[1:]),False),
           ('empty_prediction',csv_bytes([(rows[0][0],'')]+rows[1:]),False),
           ('nan_prediction',csv_bytes([(rows[0][0],'NaN')]+rows[1:]),False),
           ('inf_prediction',csv_bytes([(rows[0][0],'Inf')]+rows[1:]),False),
           ('bad_encoding',b'\xff\xff',False),('empty_csv',b'',False)]
    tests=[]
    for name,payload,success in cases:
        tests.append((name,[('submission_val.csv',payload,ordinary),('submission_test.csv',valid_b,ordinary)],success))
    tests += [
        ('extra_member',[('submission_val.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary),('x.txt',b'x',ordinary)],False),
        ('nested_path',[('nested/submission_val.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary)],False),
        ('path_traversal',[('../val_labels.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary)],False),
        ('duplicate_member',[('submission_val.csv',valid,ordinary),('submission_val.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary)],False),
        ('symlink',[('submission_val.csv',valid,stat.S_IFLNK|0o777),('submission_test.csv',valid_b,ordinary)],False),
        ('directory_member',[('submission_val.csv',b'',stat.S_IFDIR|0o755),('submission_test.csv',valid_b,ordinary)],False),
        ('oversize_member',[('submission_val.csv',b'A'*65537,ordinary),('submission_test.csv',valid_b,ordinary)],False),
        ('no_members',[],False),('corrupt_archive',None,False),
        ('missing_archive',None,False),('oversize_archive',None,False),
        ('encrypted_member',[('submission_val.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary)],False),
        ('missing_official_labels',[('submission_val.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary)],False),
        ('missing_B_member',[('submission_val.csv',valid,ordinary)],False),
        ('missing_A_member',[('submission_test.csv',valid_b,ordinary)],False),
        ('legacy_single_csv',[('submission.csv',csv_bytes(rows+rows_b),ordinary)],False),
        ('swapped_boards',[('submission_val.csv',valid_b,ordinary),('submission_test.csv',valid,ordinary)],False),
        ('A_ids_used_for_B',[('submission_val.csv',valid,ordinary),('submission_test.csv',valid,ordinary)],False),
        ('B_invalid_class',[('submission_val.csv',valid,ordinary),('submission_test.csv',csv_bytes([(rows_b[0][0],'NaN')]+rows_b[1:]),ordinary)],False),
        ('official_boards_overlap',[('submission_val.csv',valid,ordinary),('submission_test.csv',valid_b,ordinary)],False),
    ]
    wrong_a=csv_bytes([(k,module.CLASSES[(module.CLASSES.index(v)+1)%3]) for k,v in rows])
    wrong_b=csv_bytes([(k,module.CLASSES[(module.CLASSES.index(v)+1)%3]) for k,v in rows_b])
    tests += [('A_changed_B_unchanged',[('submission_val.csv',wrong_a,ordinary),('submission_test.csv',valid_b,ordinary)],True),
              ('B_changed_A_unchanged',[('submission_val.csv',valid,ordinary),('submission_test.csv',wrong_b,ordinary)],True)]
    summary=[]
    for name,entries,success in tests:
        dest=RECORDS/'scorer_cases'/name; shutil.copytree(TASK/'metrics',dest)
        protected={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in dest.iterdir() if p.is_file()}
        archive=dest/'submission.zip'
        if entries is not None: make_zip(archive,entries)
        elif name=='corrupt_archive': archive.write_bytes(b'not a zip')
        elif name=='oversize_archive': archive.write_bytes(b'A'*131073)
        if name=='encrypted_member':
            b=bytearray(archive.read_bytes())
            for signature,offset in [(b'PK\x03\x04',6),(b'PK\x01\x02',8)]:
                position=b.index(signature)+offset
                struct.pack_into('<H',b,position,struct.unpack_from('<H',b,position)[0]|1)
            archive.write_bytes(b)
        if name=='missing_official_labels':
            (dest/'test_labels.csv').rename(dest/'saved_labels.csv'); protected.pop('test_labels.csv')
        if name=='official_boards_overlap':
            (dest/'test_labels.csv').write_bytes((dest/'val_labels.csv').read_bytes())
            protected['test_labels.csv']=hashlib.sha256((dest/'test_labels.csv').read_bytes()).hexdigest()
        outcome=judge(dest); assert outcome['status']==success,(name,outcome)
        expected_a=0.0 if name=='A_changed_B_unchanged' or not success else 1.0
        expected_b=0.0 if name=='B_changed_A_unchanged' or not success else 1.0
        assert outcome['score']['public_a']==expected_a and outcome['score']['private_b']==expected_b,(name,outcome)
        for filename,hash_value in protected.items():
            assert hashlib.sha256((dest/filename).read_bytes()).hexdigest()==hash_value
        if not success:
            assert str(ROOT) not in outcome['msg'] and 'test_00' not in outcome['msg'] and 'val_00' not in outcome['msg']
        summary.append({'case':name,'expected_success':success,'passed':True,'result':outcome})
    dump(RECORDS/'scorer_tests.json',{'oracle_macro_f1':oracle,'hand_example':1/6,'cases':summary,
                                     'passed':len(summary),'total':len(summary)})
    return len(summary)


def main():
    global RECORDS
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,help='Fresh result directory; do not overwrite prior evidence.')
    args=parser.parse_args()
    if args.output_dir:
        RECORDS=args.output_dir.resolve()
    if RECORDS.exists() and any(RECORDS.iterdir()):
        raise FileExistsError('Result directory is not empty; choose --output-dir with a new directory.')
    RECORDS.mkdir(parents=True,exist_ok=True)
    for key in ['JUPYTER_RUNTIME_DIR','JUPYTER_CONFIG_DIR','IPYTHONDIR','JUPYTER_DATA_DIR']:
        Path(ENV[key]).mkdir(parents=True,exist_ok=True)
    packages={}
    for key in ['numpy','pandas','scikit-learn','scipy','joblib','threadpoolctl','nbformat','nbclient','nbconvert','ipykernel','psutil']:
        packages[key]=metadata.version(key)
    dump(RECORDS/'environment.json',{'python':sys.version,'executable':sys.executable,'os':platform.platform(),
         'machine':platform.machine(),'processor':platform.processor(),'logical_cpu_count':psutil.cpu_count(),
         'physical_cpu_count':psutil.cpu_count(logical=False),'host_ram_gib':psutil.virtual_memory().total/2**30,
         'packages':packages,'gpu_used':False,'thread_limits':{k:ENV[k] for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']},
         'resource_note':'50 ms sampled sum of process-tree RSS; includes launcher and kernel; shared pages may be counted twice. CPU is sampled cumulative process time, excludes very short exited processes.'})
    runs=notebook_runs()
    comparison=measured([sys.executable,str(ROOT/'tools/compare.py')],RECORDS/'comparison')
    assert comparison['returncode']==0,(RECORDS/'comparison/stderr.log').read_text(encoding='utf8')
    n=contract_tests()
    print(json.dumps({'notebook_runs':len(runs),'scorer_cases_passed':n,
       'scores':[{ 'solution':r['solution'],'mode':r['mode'],'A':r['score']['score']['public_a'],
                  'B':r['score']['score']['private_b']} for r in runs]},ensure_ascii=False))


if __name__=='__main__':
    main()
