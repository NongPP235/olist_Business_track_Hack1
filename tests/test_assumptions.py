"""Historical cutoff, complete inputs and honest scenario comparisons."""
import json
from pathlib import Path
import pandas as pd
from fastapi.testclient import TestClient
from api.main import app
from api.operations import data,workspace
from domain.operations import Scenario,evaluate
from domain.assumptions import PRESETS,make_assumed_scenario
from ml.assumption_data import historical_evidence

ROOT=Path(__file__).resolve().parents[1]
client=TestClient(app)


def evidence():
    return json.loads((ROOT/'artifacts/operations_assumptions.json').read_text(encoding='utf-8'))


def test_history_uses_only_approved_purchases_before_cutoff_and_scopes_sellers():
    orders=pd.DataFrame([
        dict(order_id='known-a',order_purchase_timestamp='2017-11-15',order_approved_at='2017-11-15'),
        dict(order_id='known-b',order_purchase_timestamp='2017-11-16',order_approved_at='2017-11-16'),
        dict(order_id='approval-future',order_purchase_timestamp='2017-11-16',order_approved_at='2017-11-18'),
        dict(order_id='purchase-future',order_purchase_timestamp='2017-11-18',order_approved_at='2017-11-18'),
        dict(order_id='too-old',order_purchase_timestamp='2017-10-01',order_approved_at='2017-10-01')])
    items=pd.DataFrame([dict(order_id=key,order_item_id=i+1,product_id='p',seller_id='b' if key=='known-b' else 'a',freight_value=10 if key.startswith('known') else 999)
                        for i,key in enumerate(orders.order_id)])
    products=pd.DataFrame([dict(product_id='p',product_category_name='cat',product_weight_g=300,product_length_cm=10,product_width_cm=10,product_height_cm=10)])
    trans=pd.DataFrame([dict(product_category_name='cat',product_category_name_english='category')])
    result=historical_evidence(orders,items,products,trans,'2017-11-17')
    assert result['history_rows']==2 and all(result['checks'].values())
    assert result['seller_sku']['a:p']['units_28d']==1
    assert result['seller_sku']['b:p']['units_28d']==1
    assert result['global_median_freight']==10


def test_three_presets_fill_all_products_without_changing_received_orders():
    raw=Scenario.model_validate(next(p for p in data()['profiles'].values() if p['scenario']['orders'])['scenario'])
    original=raw.model_dump()
    for preset in PRESETS:
        scenario=make_assumed_scenario(raw,preset['key'],evidence())
        assert [o.model_dump() for o in scenario.orders]==[o.model_dump() for o in raw.orders]
        assert scenario.start_at==raw.start_at
        assert all(p.on_hand is not None and p.reserved_other is not None and p.variable_cost is not None and p.stock_source=='assumed' for p in scenario.products)
        result=evaluate(scenario)
        assert result['complete'] and not result['missing_inputs']
        assert result['finance']['seller_loss_brl'] is not None
        assert not result['calibrated']
    assert raw.model_dump()==original and all(p.on_hand is None for p in raw.products)


def test_assumed_reservations_never_double_subtract_current_plan_reservations():
    sid=data()['queue'][0]['seller_id']
    scenario=make_assumed_scenario(Scenario.model_validate(data()['profiles'][sid]['scenario']),'trend',evidence())
    assert evaluate(scenario)['summary']['shortage_units']==0
    for p in scenario.products:assert p.reserved_for_plan<=max(0,p.on_hand-p.reserved_other)


def test_ready_preset_never_reduces_stock_of_fast_moving_small_products():
    raw=Scenario.model_validate(data()['profiles'][data()['queue'][0]['seller_id']]['scenario'])
    hist=evidence()
    for p in raw.products:
        hist['seller_sku'][f'{raw.seller_id}:{p.product_id}']={'units_28d':280,'units_7d':70,'median_freight':10}
        p.weight_g=300;p.volume_cm3=1000
    trend=make_assumed_scenario(raw,'trend',hist)
    ready=make_assumed_scenario(raw,'ready',hist)
    assert all(b.on_hand>=a.on_hand for a,b in zip(trend.products,ready.products))


def test_scenario_determinism_and_overdue_deadlines_are_preserved():
    sid=next(x['seller_id'] for x in data()['queue'] if x['nearest_deadline']<data()['as_of'])
    raw=Scenario.model_validate(data()['profiles'][sid]['scenario'])
    a=make_assumed_scenario(raw,'tight',evidence());b=make_assumed_scenario(raw,'tight',evidence())
    assert a.model_dump()==b.model_dump()
    ready=make_assumed_scenario(raw,'ready',evidence())
    assert ready.assumptions.overdue_orders>0
    assert evaluate(ready)['summary']['base_late_orders']>=ready.assumptions.overdue_orders
    assert ready.finance.margin_pct==a.finance.margin_pct==25
    assert ready.finance.lost_sales_pct==a.finance.lost_sales_pct==20


def test_all_active_seller_results_are_complete_with_identical_order_totals():
    report=json.loads((ROOT/'artifacts/operations_scenario_results.json').read_text(encoding='utf-8'))
    assert report['active_sellers']==len(data()['queue'])==518
    assert all(report['history_checks'].values())
    for preset in PRESETS:
        rows=[r[preset['key']] for r in report['seller_results'].values()]
        assert all(r['complete'] and r['seller_loss_brl'] is not None for r in rows)
        assert sum(r['orders'] for r in rows)==data()['summary']['seller_orders']
        assert sum(r['units'] for r in rows)==data()['summary']['units']


def test_api_keeps_original_unknowns_and_offers_three_tagged_scenarios():
    profile=workspace(data()['queue'][0]['seller_id'])
    assert profile['default_assumption']=='trend'
    assert all(p['on_hand'] is None for p in profile['scenario']['products'])
    assert len(profile['assumption_options'])==3
    for option in profile['assumption_options']:
        assert option['scenario']['assumptions']['key']==option['key']
        assert option['scenario']['assumptions']['history_cutoff']==data()['as_of']


def test_saved_scenario_retains_assumption_provenance(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'assumptions.sqlite3'))
    sid=data()['queue'][0]['seller_id']
    s=make_assumed_scenario(Scenario.model_validate(data()['profiles'][sid]['scenario']),'ready',evidence())
    saved=client.post('/api/operations/cases',json={'scenario':s.model_dump(mode='json')})
    assert saved.status_code==200
    loaded=client.get('/api/operations/cases/'+saved.json()['id']).json()
    assert loaded['scenario']['assumptions']==s.model_dump(mode='json')['assumptions']
    assert loaded['result']['complete']
