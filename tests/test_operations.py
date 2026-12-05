import pytest
from fastapi.testclient import TestClient
from api.main import app
from api.operations import example,data
from domain.operations import Scenario,evaluate

client=TestClient(app)


def case(**changes):
    body=example();body.update(changes)
    return Scenario.model_validate(body)


def stock_case(on_hand=10,reserved_other=0,reserved_for_plan=0,qty=9):
    s=case();s.products=s.products[:1];p=s.products[0]
    p.on_hand=on_hand;p.reserved_other=reserved_other;p.reserved_for_plan=reserved_for_plan
    p.minutes_low=p.minutes_mode=p.minutes_high=1
    s.orders=s.orders[:1];s.orders[0].order_id='one';s.orders[0].deadline=s.start_at.replace(hour=17)
    from domain.operations import Line
    s.orders[0].lines=[Line(product_id=p.product_id,quantity=qty)]
    s.team.hours_per_day=8;s.team.utilization=1;s.team.overhead_minutes=0
    return s


def test_demonstration_finance_and_paid_hours_reconcile():
    r=evaluate(case())
    assert r['summary']['units']==12
    assert r['summary']['person_minutes']==72
    assert r['summary']['shortage_units']==1
    assert r['summary']['base_late_orders']==2
    assert r['summary']['paid_labor_brl']==pytest.approx(17.04)
    f=r['finance']
    assert f['merchandise_exposure_brl']==600
    assert f['lost_sales_brl']==120
    assert f['lost_contribution_brl']==30
    assert f['handling_brl']==10 and f['expedite_brl']==16
    assert f['seller_loss_brl']==56
    assert f['seller_loss_brl']!=56+17.04
    assert r['event_type']=='late_handoff' and r['calibrated'] is False


def test_reserved_for_plan_is_not_subtracted_a_second_time():
    a=evaluate(stock_case(reserved_other=3,reserved_for_plan=0))
    b=evaluate(stock_case(reserved_other=0,reserved_for_plan=3))
    assert a['summary']['shortage_units']==2
    assert b['summary']['shortage_units']==0


def test_shared_stock_cannot_fill_two_orders_twice():
    s=stock_case(on_hand=5,qty=3)
    second=s.orders[0].model_copy(deep=True);second.order_id='two';s.orders.append(second)
    r=evaluate(s)
    assert r['summary']['shortage_units']==1
    assert sum(a['allocated'] for o in r['orders'] for a in o['allocations'])==5


def test_blank_stock_differs_from_known_zero():
    s=stock_case(on_hand=None)
    unknown=evaluate(s)
    assert not unknown['complete']
    assert unknown['orders'][0]['risk_fraction'] is None
    assert unknown['finance']['seller_loss_brl'] is None
    s.products[0].on_hand=0
    zero=evaluate(s)
    assert zero['complete'] and zero['orders'][0]['risk_fraction']==1


def test_inbound_after_deadline_does_not_make_order_ready():
    from domain.operations import Inbound
    s=stock_case(on_hand=0,qty=1);s.orders[0].deadline=s.start_at.replace(hour=10)
    s.products[0].inbound=[Inbound(quantity=1,available_at=s.start_at.replace(hour=11))]
    assert evaluate(s)['summary']['shortage_units']==1
    s.products[0].inbound[0].available_at=s.start_at.replace(hour=9,minute=30)
    r=evaluate(s)
    assert r['summary']['shortage_units']==0 and r['summary']['base_late_orders']==0
    assert '09:31' in r['orders'][0]['finish_at']


def test_more_workers_fix_time_but_not_missing_stock():
    s=case();baseline=evaluate(s);s.team.workers=4
    after=evaluate(s)
    assert after['summary']['base_late_orders']<baseline['summary']['base_late_orders']
    assert after['summary']['shortage_units']==1
    s.products[2].on_hand=3
    fixed=evaluate(s)
    assert fixed['summary']['base_late_orders']==0
    assert fixed['finance']['seller_loss_brl']==0


def test_daily_capacity_can_be_enough_while_early_deadline_is_missed():
    s=stock_case(qty=9);s.orders[0].deadline=s.start_at.replace(minute=1)
    r=evaluate(s)
    assert r['summary']['person_minutes']<s.team.workers*8*60
    assert r['summary']['base_late_orders']==1


def test_zero_workers_and_prepared_quantities():
    s=stock_case(qty=5,on_hand=3);s.orders[0].lines[0].prepared=2
    r=evaluate(s)
    assert r['summary']['units']==3 and r['summary']['person_minutes']==3
    assert r['summary']['shortage_units']==0
    s.team.workers=0
    assert evaluate(s)['orders'][0]['risk_fraction']==1


def test_shifts_respect_gaps_and_wages_are_paid_hours():
    from domain.operations import Shift
    s=stock_case(qty=1);p=s.products[0];p.minutes_low=p.minutes_mode=p.minutes_high=30
    s.team.workers=1;s.orders[0].deadline=s.start_at.replace(hour=10,minute=20)
    s.team.shifts=[Shift(start=s.start_at,end=s.start_at.replace(minute=15)),Shift(start=s.start_at.replace(hour=10),end=s.start_at.replace(hour=10,minute=30))]
    r=evaluate(s)
    assert '10:15' in r['orders'][0]['finish_at']
    assert r['summary']['paid_labor_brl']==pytest.approx(.75*4.26)


def test_missing_finance_remains_unknown_and_cost_mode_is_supported():
    s=case();s.finance.margin_pct=None
    assert evaluate(s)['finance']['seller_loss_brl'] is None
    for p in s.products:p.variable_cost=p.price*.75
    assert evaluate(s)['finance']['seller_loss_brl']==56
    s.products[0].variable_cost=s.products[0].price+1
    assert evaluate(s)['finance']['seller_loss_brl'] is None


def test_large_item_can_require_two_people_at_once():
    s=stock_case(qty=1);s.products[0].people_per_unit=2;s.team.workers=1
    assert evaluate(s)['summary']['base_late_orders']==1
    s.team.workers=2
    r=evaluate(s)
    assert r['summary']['base_late_orders']==0
    assert r['summary']['person_minutes']==2


def test_large_workloads_report_reduced_simulation_rounds():
    s=stock_case(qty=5000,on_hand=5000)
    s.simulations=1000
    r=evaluate(s)
    assert 50<=r['simulations']<1000
    assert r['simulation_runs_performed']==r['simulations']
    assert r['orders'][0]['risk_fraction'] is not None


def test_aggregate_does_not_invent_per_order_risk_or_profit():
    body=example();body.update(mode='aggregate',orders=[],aggregate_quantities={'S':6,'M':4,'L':2},aggregate_order_count=3,common_deadline='2017-11-24T17:00')
    r=evaluate(Scenario.model_validate(body))
    assert r['orders']==[] and r['summary']['orders']==3
    assert r['summary']['expected_late_orders'] is None
    assert r['finance']['seller_loss_brl'] is None
    assert r['summary']['person_minutes']==72
    body['aggregate_quantities']={};body['aggregate_order_count']=0
    assert evaluate(Scenario.model_validate(body))['summary']['units']==0


@pytest.mark.parametrize('change',[{'timezone':'invalid'},{'unwanted_api_key':'x'},{'simulations':0},{'team':{'workers':-1}},{'products':[]}])
def test_invalid_contract_is_rejected(change):
    body=example();body.update(change)
    assert client.post('/api/operations/evaluate',json=body).status_code==422


def test_queue_and_profile_have_no_future_order_outcomes():
    d=data();assert all(d['checks'].values())
    assert d['summary']['units']==sum(x['units'] for x in d['queue'])
    r=client.get('/api/operations/queue?limit=3').json()
    assert len(r['items'])==3
    profile=client.get('/api/operations/sellers/'+r['items'][0]['seller_id']).json()
    assert profile['scenario']['source_as_of']=='2017-11-17T00:00:00'
    assert all(p['on_hand'] is None for p in profile['scenario']['products'])
    assert all('order_delivered_customer_date' not in o for o in profile['scenario']['orders'])


def test_sqlite_roundtrip_and_observation_survive_new_connection(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'cases.sqlite3'))
    saved=client.post('/api/operations/cases',json={'scenario':example()})
    assert saved.status_code==200
    id=saved.json()['id']
    loaded=client.get('/api/operations/cases/'+id).json()
    assert loaded['result']['finance']['seller_loss_brl']==56
    assert client.get('/api/operations/cases').json()['items'][0]['id']==id
    obs=client.post(f'/api/operations/cases/{id}/observations',json={'order_id':'B-002','prep_minutes':28,'note':'test observation'})
    assert obs.status_code==200
    assert client.get(f'/api/operations/cases/{id}/observations').json()['items'][0]['prep_minutes']==28
    assert client.post(f'/api/operations/cases/{id}/observations',json={'order_id':'other','prep_minutes':2}).status_code==422
    assert client.get('/api/operations/cases/not-found').status_code==404
