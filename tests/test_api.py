import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from api.main import app, data, Scenario
from api.scenario import simulate, staffing
from ml.predict import score_seller, bundle

client=TestClient(app)


def test_actual_training_and_data_checks():
    d=data()
    assert len(d['manifest'])==9
    assert all(c['passed'] for c in d['report']['checks'])
    assert 'risk-model' in d['report']['executed_cells']
    assert len(d['sellers'])==d['report']['partitions']['test_d']
    assert all(len(t['sha256'])==64 for t in d['manifest'])


def test_reloaded_models_match_frozen_predictions():
    for row in data()['sellers'][::79]:
        result=score_seller(row)
        for key in ['predicted_orders','predicted_units','risk_score']:
            assert result[key]==pytest.approx(row[key],abs=1e-8)


def test_models_selected_on_validation_not_holdout():
    d=data()
    for task in ['y_orders','y_units']:
        scores=[x for x in d['validation_metrics'] if x['task']==task]
        best=min(scores,key=lambda x:x['WAPE'])['method']
        assert d['model_card']['demand_selected'][task]==best
    risk=[x for x in d['validation_metrics'] if x['task']=='risk_any_late']
    assert d['model_card']['risk_selected']==max(risk,key=lambda x:(x['PR_AUC'],-x['Brier']))['method']


def test_reported_holdout_forecast_metrics_recompute():
    d=data();h=pd.DataFrame(d['holdout'])
    metric=next(x for x in d['test_metrics'] if x['task']=='y_orders' and x['method']=='selected')
    wape=np.abs(h.y_orders-h.predicted_orders).sum()/h.y_orders.sum()
    assert metric['WAPE']==pytest.approx(wape)
    assert h.y_orders.sum()==metric['actual_total']


def test_search_pagination_and_no_future_targets():
    response=client.get('/api/sellers?state=SP&limit=3')
    assert response.status_code==200
    rows=response.json()['items']
    assert len(rows)==3 and all(r['seller_state']=='SP' for r in rows)
    assert not any(k.startswith('y_') for k in rows[0])
    assert client.get('/api/sellers?q=no_such_seller_@@').json()['total']==0
    assert client.get('/api/sellers?offset=999999').json()['items']==[]


def test_detail_and_sku_reconciliation():
    s=data()['sellers'][0]
    result=client.get('/api/sellers/'+s['seller_id'])
    assert result.status_code==200
    detail=result.json()
    assert sum(sku['planning_units'] for sku in detail['sku'])==detail['seller']['planning_upper_units']
    assert detail['prediction']['risk_score']==pytest.approx(s['risk_score'])
    assert client.get('/api/sellers/not-found').status_code==404


def test_missing_stock_stays_unknown():
    s=data()['sellers'][0]
    partial=client.post('/api/plan',json={'seller_id':s['seller_id'],'stock_on_hand':0})
    assert partial.status_code==200 and partial.json()['additional_stock_needed'] is None
    full=client.post('/api/plan',json={'seller_id':s['seller_id'],'stock_on_hand':0,'inbound':0,'reserved':0}).json()
    assert full['additional_stock_needed']==s['planning_upper_units']


@pytest.mark.parametrize('body',[{'top_n':0},{'events':0},{'reduction_days':-1},{'passthrough':2},{'utilization':0},{'unknown':1},{'service_cost':-4}])
def test_scenario_rejects_invalid_inputs(body):
    assert client.post('/api/simulate',json=body).status_code==422


def test_no_effect_scenario_still_costs_money():
    result=client.post('/api/simulate',json={'reduction_days':0}).json()
    assert result['prevented']==0
    assert result['net_12m_brl']<0
    assert result['no_help_net_12m_brl']==0
    assert client.post('/api/simulate',json={'passthrough':0}).json()['prevented']==0


def test_simulator_matches_training_grid():
    for reduction in [0,1,2]:
        for passthrough in [0,.5,1]:
            result=simulate(data(),Scenario(reduction_days=reduction,passthrough=passthrough))
            row=next(r for r in data()['time_scenarios'] if r['reduction_days_assumed']==reduction and r['pass_through_assumed']==passthrough)
            assert result['prevented']==row['late_customer_orders_prevented_scenario']
            profit=next(r for r in data()['profit_scenarios'] if r['reduction_days_assumed']==reduction and r['pass_through_assumed']==passthrough)
            assert result['net_12m_brl']==pytest.approx(profit['net_12m_brl'])


def test_staffing_increases_with_workload_and_zero_case():
    assert staffing(0,1,5,6,.75,15)['required_packers']==0
    assert staffing(1000,1,5,6,.75,15)['extra_packers']>0


def test_exports_and_health():
    assert client.get('/api/health').json()['status']=='ok'
    overview=client.get('/api/overview').json()
    assert overview['summary']['seller_count']>1000
    exported=client.get('/api/export/sellers.csv')
    assert exported.status_code==200 and 'seller_id' in exported.text
    assert client.get('/api/sellers?limit=10000').status_code==422


def test_no_production_claim_and_no_customer_data_exposed():
    overview=client.get('/api/overview').json()
    assert 'PROTOTYPE' in overview['model_card']['status']
    assert not next(g for g in overview['release_gate'] if g['gate']=='causal_benefit_proven')['passed']
    def no_customer_columns(value):
        if isinstance(value,dict):
            assert not {'customer_id','customer_unique_id','review_comment_message'}.intersection(value)
            for nested in value.values():no_customer_columns(nested)
        elif isinstance(value,list):
            for nested in value:no_customer_columns(nested)
    no_customer_columns(overview)


def test_model_artifacts_are_present():
    root=Path(__file__).resolve().parents[1]/'artifacts'
    for filename in ['model_bundle.joblib','y_orders_poisson_model.joblib','y_units_poisson_model.joblib','risk_model.joblib','Olist_Local_Trained.ipynb']:
        assert (root/filename).stat().st_size>0


def test_runtime_policy_and_docs_use_local_assets():
    response=client.get('/api/health')
    assert "connect-src 'self'" in response.headers['content-security-policy']
    docs=client.get('/docs')
    assert docs.status_code==200
    assert '/docs-assets/swagger-ui-bundle.js' in docs.text
    assert 'cdn.jsdelivr.net' not in docs.text
    assert client.get('/docs-assets/swagger-ui-bundle.js').status_code==200


def test_startup_warms_trusted_local_models_before_requests():
    bundle.cache_clear()
    with TestClient(app) as ready:
        assert bundle.cache_info().currsize==1
        assert ready.get('/api/health').status_code==200
