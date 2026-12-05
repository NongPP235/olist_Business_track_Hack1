import pandas as pd
import pytest
from fastapi.testclient import TestClient
from api.main import app
from api.operations import data,example
from domain.operations import Scenario,evaluate
from ml.operations_data import destinations_by_order
from ml.loss_evidence import DEFAULT_SOURCE


def test_destination_join_preserves_missing_customers_and_order_grain():
    orders=pd.DataFrame({'order_id':['one','two','three','four'],'customer_id':['a','b','absent','empty']})
    customers=pd.DataFrame({'customer_id':['a','b','empty'],'customer_state':['SP','AM',None]})
    assert destinations_by_order(orders,customers)=={'one':'SP','two':'AM','three':None,'four':None}
    with pytest.raises(pd.errors.MergeError):
        destinations_by_order(orders,pd.concat([customers,customers.iloc[:1]]))


def test_destination_is_optional_metadata_and_does_not_change_risk():
    old=Scenario.model_validate(example())
    assert all(o.destination_state is None for o in old.orders)
    routed=old.model_copy(deep=True)
    routed.orders[0].destination_state='SP'
    assert evaluate(routed)==evaluate(old)
    assert Scenario.model_validate(routed.model_dump()).orders[0].destination_state=='SP'


def test_historical_destinations_match_original_customer_rows():
    if not DEFAULT_SOURCE.exists():pytest.skip('Original local CSV directory is unavailable')
    orders=pd.read_csv(DEFAULT_SOURCE/'olist_orders_dataset.csv',usecols=['order_id','customer_id'])
    customers=pd.read_csv(DEFAULT_SOURCE/'olist_customers_dataset.csv',usecols=['customer_id','customer_state'])
    expected=destinations_by_order(orders,customers)
    jobs=[o for p in data()['profiles'].values() for o in p['scenario']['orders']]
    assert jobs
    assert all(o['destination_state']==expected[o['order_id']] for o in jobs)
    coverage=data()['destination_coverage']
    assert coverage['seller_orders']==len(jobs)
    assert coverage['with_destination']+coverage['missing_destination']==len(jobs)


def test_saved_case_retains_destinations_and_allows_missing_values(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'destinations.sqlite3'))
    body=example()
    body['orders'][0]['destination_state']='SP'
    client=TestClient(app)
    saved=client.post('/api/operations/cases',json={'scenario':body})
    assert saved.status_code==200
    loaded=client.get('/api/operations/cases/'+saved.json()['id']).json()['scenario']
    assert loaded['orders'][0]['destination_state']=='SP'
    assert loaded['orders'][1]['destination_state'] is None
