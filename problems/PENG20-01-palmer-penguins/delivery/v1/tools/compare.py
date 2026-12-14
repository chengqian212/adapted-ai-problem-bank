"""Training-only CV comparisons with one frozen holdout; not a seed/split search."""
from pathlib import Path
import json
import time

import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[1]
TASK = ROOT/'palmer_penguins_task'
OUT = ROOT/'teacher'
SEED = 20261214
FEATURES = ['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']
CLASSES = ['Adelie','Chinstrap','Gentoo']


def main():
    train = pd.read_csv(TASK/'train/train.csv')
    # Neither test inputs nor labels are loaded until all model choices have been locked.
    cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
    settings = [
        ('majority_baseline', DummyClassifier(strategy='most_frequent'), {}, FEATURES),
        ('shallow_tree', DecisionTreeClassifier(random_state=SEED), {'max_depth':[1,2,3]}, FEATURES),
        ('random_forest', RandomForestClassifier(n_estimators=200,random_state=SEED,n_jobs=1),
         {'max_depth':[3,None],'min_samples_leaf':[1,3]}, FEATURES),
        ('body_mass_only', make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,random_state=SEED)),
         {'logisticregression__C':[0.1,1.0,10.0,100.0]}, ['body_mass_g']),
        ('bill_pair', make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,random_state=SEED)),
         {'logisticregression__C':[0.1,1.0,10.0,100.0]}, FEATURES[:2]),
        ('reference_logistic', make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000,random_state=SEED)),
         {'logisticregression__C':[0.1,1.0,10.0,100.0]}, FEATURES),
    ]
    frozen=[]
    for name,estimator,grid,features in settings:
        started=time.perf_counter()
        search=GridSearchCV(estimator,grid,scoring='f1_macro',cv=cv,n_jobs=1,refit=True,error_score='raise')
        search.fit(train[features],train['species'])
        i=search.best_index_
        entry={'method':name,'features':features,'best_params':search.best_params_,
               'selection_cv_mean':float(search.best_score_),
               'selection_cv_std':float(search.cv_results_['std_test_score'][i]),
               'selection_cv_folds':[float(search.cv_results_[f'split{k}_test_score'][i]) for k in range(5)],
               'cv_search_and_refit_seconds':time.perf_counter()-started}
        frozen.append((search.best_estimator_,entry))
    (OUT/'model_choices_before_holdout.json').write_text(json.dumps([v for _,v in frozen],indent=2),encoding='utf8')
    test=pd.read_csv(TASK/'test/test.csv')
    labels=pd.read_csv(TASK/'metrics/test_labels.csv').set_index('sample_id').loc[test['sample_id'],'species']
    results=[]
    for model,entry in frozen:
        started=time.perf_counter(); pred=model.predict(test[entry['features']])
        entry.update({'predict_seconds':time.perf_counter()-started,
                      'test_macro_f1':float(f1_score(labels,pred,labels=CLASSES,average='macro',zero_division=0)),
                      'test_accuracy':float(accuracy_score(labels,pred)),
                      'confusion_matrix_class_order':CLASSES,
                      'confusion_matrix':confusion_matrix(labels,pred,labels=CLASSES).tolist(),
                      'classification_report':classification_report(labels,pred,labels=CLASSES,output_dict=True,zero_division=0)})
        pd.DataFrame({'sample_id':test['sample_id'],'species':pred}).to_csv(OUT/f"{entry['method']}_predictions.csv",index=False)
        results.append(entry)
    (OUT/'method_comparison.json').write_text(json.dumps({'seed':SEED,'train':273,'test':69,
        'cv_note':'Selection CV, not an unbiased nested-CV performance estimate. Same five folds for all methods.',
        'reference_chosen_before_holdout':True,'methods':results},ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps([{k:v[k] for k in ['method','selection_cv_mean','test_macro_f1','test_accuracy']} for v in results]))


if __name__=='__main__':
    main()
