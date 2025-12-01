from pathlib import Path
import pytest
from ml.pipeline import fit,predict,OPTIONS
from ml.data import parse,profile
@pytest.mark.parametrize('task,algo',[(t,a) for t in OPTIONS for a in OPTIONS[t]])
def test_algorithm(task,algo):
 name={'classification':'churn','regression':'housing','anomaly':'transactions'}[task]
 df=parse(Path('examples/'+name+'.csv').read_bytes())
 df.loc[0,df.columns[0]]=float('nan')
 c=dict(features=list(df.columns[:-1]),target=df.columns[-1],seed=4,task=task,trees=10,depth=3,holdout=.2,cv=False,time=None,contamination=.05)
 bundle,m,env=fit(df,c,algo,lambda s:None)
 assert m['scores'] and m['train_rows']+m['validation_rows']==len(df.drop_duplicates())
 assert len(predict(bundle,[df.iloc[2,:-1].to_dict()]))==1
