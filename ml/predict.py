"""Load only our locally produced trusted model bundle, with validation-selected fallbacks."""
from functools import lru_cache
from pathlib import Path
import joblib
import numpy as np
import pandas as pd


@lru_cache
def bundle():
    return joblib.load(Path(__file__).resolve().parents[1]/'artifacts/model_bundle.joblib')


def score_seller(seller):
    b=bundle()
    frame=pd.DataFrame([seller])[b['features']]
    forecasts={}
    for target, history in [('y_orders','orders_28'),('y_units','units_28')]:
        forecasts[target]=max(0,float(seller[history]*b['horizon_days']/28 if b['demand_choice'][target]=='baseline_28d' else b['demand_models'][target].predict(frame)[0]))
    if b['risk_choice']=='history_volume':
        risk=1-(1-seller['late_rate_smoothed'])**max(0,seller['orders_28']*b['horizon_days']/28)
    elif b['risk_choice']=='prevalence':
        risk=b['fit_prevalence']
    else:
        risk=b['risk_model'].predict_proba(frame)[0,1]
    return {'predicted_orders':forecasts['y_orders'],'predicted_units':max(forecasts.values()),
            'risk_score':float(np.clip(risk,0,1)), 'as_of':'2017-11-17',
            'demand_methods':b['demand_choice'],'risk_method':b['risk_choice']}
