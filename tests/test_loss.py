import pytest
from fastapi.testclient import TestClient
from api.main import app
from api.loss import evidence,calculate,LossSettings

client=TestClient(app)


def settings(**overrides):
    return LossSettings(**({'seller_id':evidence()['profiles'][0]['seller_id'],'orders':100,
                         'average_order_value':200,'late_arrival_pct':20}|overrides))


def test_asof_evidence_and_review_denominators_reconcile():
    d=evidence()
    assert all(d['checks'].values())
    assert d['as_of']=='2017-11-17T00:00:00'
    assert d['methodology']['causal_effect_estimated'] is False
    assert sum(p['history']['delivered_orders'] for p in d['profiles'])==d['global_history']['delivered_orders']
    for group in ['on_time_reviews','late_arrival_reviews']:
        assert sum(p['history'][group]['reviewed_orders'] for p in d['profiles'])==d['global_history'][group]['reviewed_orders']
        r=d['global_history'][group]
        assert r['low_score_rate']==pytest.approx(r['low_score_orders']/r['reviewed_orders'])


def test_exposure_is_not_lost_revenue_or_margin():
    result=calculate(settings(lost_sales_pct=10,seller_margin_pct=20,handling_cost_per_late=5,platform_commission_pct=10))
    assert result['late_orders']==20
    assert result['merchandise_value_exposed_brl']==4000
    assert result['lost_orders_scenario']==2
    assert result['lost_sales_scenario_brl']==400
    assert result['lost_margin_scenario_brl']==80
    assert result['extra_handling_scenario_brl']==100
    assert result['seller_loss_scenario_brl']==180
    assert result['platform_commission_loss_scenario_brl']==40
    assert result['seller_loss_scenario_brl']!=4000


def test_missing_finance_is_unknown_not_zero():
    result=calculate(settings())
    assert result['merchandise_value_exposed_brl']==4000
    for key in ['lost_sales_scenario_brl','lost_margin_scenario_brl','extra_handling_scenario_brl','seller_loss_scenario_brl','platform_commission_loss_scenario_brl']:
        assert result[key] is None
    assert result['financial_inputs_complete'] is False


def test_no_late_orders_produce_no_loss_when_assumptions_complete():
    result=calculate(settings(late_arrival_pct=0,lost_sales_pct=100,seller_margin_pct=20,handling_cost_per_late=5))
    assert result['late_orders']==result['merchandise_value_exposed_brl']==result['seller_loss_scenario_brl']==0


def test_no_lost_sale_can_still_have_handling_cost():
    result=calculate(settings(lost_sales_pct=0,seller_margin_pct=20,handling_cost_per_late=5))
    assert result['lost_sales_scenario_brl']==0
    assert result['seller_loss_scenario_brl']==100


def test_high_unpreparedness_scenario_increases_exposure():
    low=calculate(settings(late_arrival_pct=10))
    high=calculate(settings(late_arrival_pct=40))
    assert high['merchandise_value_exposed_brl']==4*low['merchandise_value_exposed_brl']


@pytest.mark.parametrize('extra',[{'late_arrival_pct':101},{'orders':-1},{'seller_margin_pct':-5},{'lost_sales_pct':110},{'risk_score':.8},{'handling_cost_per_late':-1}])
def test_loss_input_boundaries_and_no_any_late_score_as_order_rate(extra):
    body=settings().model_dump()|extra
    assert client.post('/api/loss/estimate',json=body).status_code==422


def test_loss_api_and_seller_cohort_membership():
    response=client.get('/api/loss/evidence')
    assert response.status_code==200
    d=response.json()
    assert len(d['sellers'])==1622
    assert d['profile']['seller_id']==d['sellers'][0]['seller_id']
    assert client.get('/api/loss/evidence?seller_id=unknown').status_code==404
    assert client.post('/api/loss/estimate',json=settings(seller_id='unknown').model_dump()).status_code==404
    result=client.post('/api/loss/estimate',json=settings().model_dump())
    assert result.status_code==200 and result.json()['seller_loss_scenario_brl'] is None
