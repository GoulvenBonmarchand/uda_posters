"""Check estimates, matched sample, report tables and chart inputs."""
from pathlib import Path
from docx import Document
from scipy.stats import t, f
import pandas as pd
import numpy as np

root = Path(__file__).resolve().parent
results = root/'results'
m = pd.read_csv(results/'main_sample.csv',index_col='imdb_id')
d = pd.read_csv(results/'main_design.csv',index_col='imdb_id')
assert m.index.is_unique and m.index.equals(d.index) and len(d)==1037
np.testing.assert_allclose(d.log_opening_gross,np.log(m.opening_gross_usd))
np.testing.assert_allclose(d.log_imdb_votes,np.log1p(m.imdb_num_votes))
x = d.iloc[:,:-3].to_numpy()
inv = np.linalg.inv(x.T @ x)
influence = inv @ x.T
leverage = np.sum(x.T*influence,axis=0)
df = len(x)-x.shape[1]
assert df==1000
fit = pd.read_csv(results/'fit.csv')
checks = pd.read_csv(results/'verification.csv')
assert (checks.max_abs_error<=checks.tolerance).all()
assert len(checks)==325 and len(fit)==65
slopes = pd.read_csv(results/'estimates.csv')
for outcome in d.columns[-3:]:
    y = d[outcome].to_numpy()
    coef = influence @ y
    sandwich = influence*((y-x@coef)/(1-leverage))
    covariance = sandwich@sandwich.T
    focus = coef[1:5]
    cov = covariance[1:5,1:5]
    stats = focus/np.sqrt(cov.diagonal())
    p = 2*t.sf(np.abs(stats),df)
    est = slopes.query("sample=='Main' and step==3 and outcome==@outcome")
    np.testing.assert_allclose(est.beta,focus,atol=1e-8)
    np.testing.assert_allclose(est.p,p,atol=1e-8)
    test = focus@np.linalg.solve(cov,focus)/4
    joint = fit.query("sample=='Main' and step==3 and outcome==@outcome")
    np.testing.assert_allclose(joint.joint_feature_p,f.sf(test,4,df),atol=1e-8)
    if outcome!='gross_minus_votes_sd':
        np.testing.assert_allclose(est.beta_pct,100*np.expm1(focus),atol=1e-7)
for code in ['EN','CN']:
    doc = Document(root.parent/'deliverables'/f'Team6_E_{code}.docx')
    assert len(doc.inline_shapes)==6 and len(doc.tables)==7
    for index in [3,4,5,6,7]:
        csv = pd.read_csv(results/f'Table_E{index}.csv',dtype=str,keep_default_na=False)
        table = doc.tables[index-1]
        assert len(table.rows)==len(csv)+1
        begin = 2 if index in [3,6] else 1
        for i in range(len(csv)):
            actual = [cell.text for cell in table.rows[i+1].cells][begin:]
            assert actual==csv.iloc[i,begin:].tolist(),(code,index,i)
if (results/'precision_check.csv').exists():
    assert pd.read_csv(results/'precision_check.csv').abs_diff_slope.max()<1e-6
print('Verified both documents, all three main equations, HC3 joint tests and tabulated estimates.')
