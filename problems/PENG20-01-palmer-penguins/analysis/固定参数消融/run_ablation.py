"""Replay fixed-C ablations on the current official split, without changing the task."""
from pathlib import Path
import hashlib
import json
import time
import warnings

import numpy as np
import pandas as pd
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

OUT = Path(__file__).resolve().parent
PROBLEM = OUT.parents[1]
DELIVERY = PROBLEM / 'delivery/v2'
TASK = DELIVERY / 'palmer_penguins_task'
FEATURES = ['bill_length_mm', 'bill_depth_mm', 'flipper_length_mm', 'body_mass_g']
CLASSES = ['Adelie', 'Chinstrap', 'Gentoo']
SEED = 20261214
LABELS = {'full':'完整Ref', 'no_scaling':'去掉标准化',
          'drop_bill_length_mm':'去掉喙长', 'drop_bill_depth_mm':'去掉喙深',
          'drop_flipper_length_mm':'去掉鳍肢长', 'drop_body_mass_g':'去掉体重'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def model(standardize):
    return Pipeline([('scale', StandardScaler() if standardize else 'passthrough'),
                     ('clf', LogisticRegression(C=100.0, max_iter=2000, random_state=SEED))])


def fit_record(estimator, x, y):
    start = time.perf_counter()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always', ConvergenceWarning)
        estimator.fit(x, y)
    return {'seconds': time.perf_counter()-start,
            'iterations': estimator.named_steps['clf'].n_iter_.tolist(),
            'convergence_warnings': [str(w.message) for w in caught if issubclass(w.category, ConvergenceWarning)],
            'other_warnings': [str(w.message) for w in caught if not issubclass(w.category, ConvergenceWarning)]}


def score(truth, pred):
    return float(f1_score(truth, pred, labels=CLASSES, average='macro', zero_division=0))


def main():
    inputs = [TASK/'train/train.csv', TASK/'test/val.csv', TASK/'test/test.csv',
              TASK/'metrics/val_labels.csv', TASK/'metrics/test_labels.csv',
              TASK/'contract.json', DELIVERY/'teacher/refresult.ipynb',
              DELIVERY/'teacher/split_manifest.csv', DELIVERY/'teacher/method_comparison.json']
    hashes = {str(p.relative_to(PROBLEM)): digest(p) for p in inputs}
    contract = json.loads((TASK/'contract.json').read_text(encoding='utf8'))
    assert [contract[k] for k in ['train_rows','val_rows','test_rows']] == [308,17,17]
    comparison = json.loads((DELIVERY/'teacher/method_comparison.json').read_text(encoding='utf8'))
    reference = next(m for m in comparison['methods'] if m['method']=='reference_logistic')
    assert reference['best_params']=={'logisticregression__C':100.0}
    train = pd.read_csv(TASK/'train/train.csv')
    manifest = pd.read_csv(DELIVERY/'teacher/split_manifest.csv')
    source_rows = {part:set(manifest.loc[manifest.partition==part,'source_csv_data_row'])
                   for part in ['train','val','test']}
    assert all(source_rows[a].isdisjoint(source_rows[b])
               for a,b in [('train','val'),('train','test'),('val','test')])
    boards = {}
    for board in ['val','test']:
        frame = pd.read_csv(TASK/'test'/f'{board}.csv')
        truth = pd.read_csv(TASK/'metrics'/f'{board}_labels.csv').set_index('sample_id').loc[frame.sample_id,'species'].to_numpy()
        boards[board] = (frame, truth)
    folds = list(StratifiedKFold(5,shuffle=True,random_state=SEED).split(train[FEATURES],train.species))
    assert set(np.concatenate([validation for _,validation in folds])) == set(range(308))
    fold_ids = [{'fold':i+1,'train_ids':train.iloc[a].sample_id.tolist(),
                 'validation_ids':train.iloc[b].sample_id.tolist()} for i,(a,b) in enumerate(folds)]
    configs = [('full', FEATURES, True), ('no_scaling', FEATURES, False)]
    configs += [('drop_'+f, [k for k in FEATURES if k!=f], True) for f in FEATURES]
    results = []
    for name, features, standardize in configs:
        entry = {'name':name,'label':LABELS[name],'features':features,'standardize':standardize,
                 'cv_folds':[], 'boards':{}}
        for i,(fit_idx,val_idx) in enumerate(folds):
            estimator = model(standardize)
            fit = fit_record(estimator,train.iloc[fit_idx][features],train.iloc[fit_idx].species)
            pred = estimator.predict(train.iloc[val_idx][features])
            entry['cv_folds'].append({'fold':i+1,'train_rows':len(fit_idx),'validation_rows':len(val_idx),
                                     'macro_f1':score(train.iloc[val_idx].species,pred),'fit':fit})
        cv_scores = [f['macro_f1'] for f in entry['cv_folds']]
        entry['cv_mean'] = float(np.mean(cv_scores))
        entry['cv_std'] = float(np.std(cv_scores,ddof=0))
        estimator = model(standardize)
        entry['final_fit'] = fit_record(estimator,train[features],train.species)
        for board,(frame,truth) in boards.items():
            pred = estimator.predict(frame[features])
            entry['boards'][board] = {'macro_f1':score(truth,pred),'accuracy':float(accuracy_score(truth,pred)),
                'errors':int(np.sum(truth!=pred)), 'confusion_matrix':confusion_matrix(truth,pred,labels=CLASSES).tolist(),
                'predictions':[{'sample_id':str(k),'truth':str(t),'prediction':str(p)}
                               for k,t,p in zip(frame.sample_id,truth,pred)]}
        results.append(entry)
    full = results[0]
    assert abs(full['cv_mean']-reference['selection_cv_mean'])<1e-12
    assert all(abs(full['boards'][b]['macro_f1']-reference['boards'][b]['macro_f1'])<1e-12 for b in boards)
    for entry in results:
        entry['delta_cv_from_full'] = entry['cv_mean']-full['cv_mean']
        entry['delta_A_from_full'] = entry['boards']['val']['macro_f1']-full['boards']['val']['macro_f1']
        entry['delta_B_from_full'] = entry['boards']['test']['macro_f1']-full['boards']['test']['macro_f1']
    assert all(digest(p)==hashes[str(p.relative_to(PROBLEM))] for p in inputs), 'Official input changed during this run'
    payload = {'date':'2026-12-15','scope':'diagnostic ablation only; official task unchanged',
        'input_sha256':hashes,'split':{'train':308,'A':17,'B':17},'sklearn':sklearn.__version__,
        'fixed_classifier_parameters':model(True).named_steps['clf'].get_params(),
        'parameter_selection':'none; C=100 and all other parameters held fixed across all conditions',
        'cv':'same five stratified training-only folds, shuffle=True, random_state=20261214',
        'fold_ids':fold_ids,'class_order':CLASSES,'results':results}
    (OUT/'results.json').write_text(json.dumps(payload,ensure_ascii=False,allow_nan=False,indent=2)+'\n',encoding='utf8')
    rows = ['condition,features,standardize,cv_macro_f1,cv_std,A_macro_f1,B_macro_f1,A_errors,B_errors,convergence_warnings']
    for e in results:
        count = len(e['final_fit']['convergence_warnings'])+sum(len(f['fit']['convergence_warnings']) for f in e['cv_folds'])
        rows.append(','.join([e['name'],'|'.join(e['features']),str(e['standardize']),str(e['cv_mean']),str(e['cv_std']),
            str(e['boards']['val']['macro_f1']),str(e['boards']['test']['macro_f1']),str(e['boards']['val']['errors']),
            str(e['boards']['test']['errors']),str(count)]))
    (OUT/'summary.csv').write_text('\n'.join(rows)+'\n',encoding='utf8')
    print(json.dumps([{k:e[k] for k in ['name','label','cv_mean','cv_std','delta_cv_from_full']} |
        {'A':e['boards']['val']['macro_f1'],'B':e['boards']['test']['macro_f1'],
         'A_errors':e['boards']['val']['errors'],'B_errors':e['boards']['test']['errors'],
         'convergence_warnings':len(e['final_fit']['convergence_warnings'])+
             sum(len(f['fit']['convergence_warnings']) for f in e['cv_folds'])}
        for e in results],ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
