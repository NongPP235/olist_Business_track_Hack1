"""Queue/workspace parity, historical deadline groups and stale-projection safety."""
import json
from pathlib import Path
from fastapi.testclient import TestClient
import api.operations as operations
from api.main import app
from domain.assumptions import make_assumed_scenario,PRESETS
from domain.operations import Scenario,evaluate
from domain.queue_readiness import readiness_projection

client=TestClient(app)
ROOT=Path(__file__).resolve().parents[1]


def test_queue_deadline_groups_are_disjoint_and_include_mixed_stores(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'queue.sqlite3'))
    all_rows=client.get('/api/operations/queue?limit=100').json()
    assert all_rows['projection_available']
    assert all_rows['deadline_counts']=={'all':518,'not_overdue':175,'overdue':343}
    for scope in ['not_overdue','overdue']:
        response=client.get('/api/operations/queue',params={'deadline_scope':scope,'limit':100}).json()
        assert response['total']==response['deadline_counts'][scope]
        assert all(r['deadline_status']==scope for r in response['items'])
        assert all(bool(r['overdue_orders'])==(scope=='overdue') for r in response['items'])
        assert [r['nearest_deadline'] for r in response['items']]==sorted(r['nearest_deadline'] for r in response['items'])
    metadata=operations.queue_deadlines()
    mixed=[r for r in metadata.values() if r['overdue_orders'] and r['upcoming_orders']]
    assert len(mixed)==78 and all(r['next_upcoming_deadline']>=operations.data()['as_of'] for r in mixed)
    assert any(r['nearest_deadline'].startswith('2016-') for r in metadata.values())


def test_queue_selected_preset_matches_workspace_evaluation(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'queue.sqlite3'))
    sid='d71d863e5ef30d94e440c11be17dcd8f'
    profile=operations.workspace(sid)
    for preset in PRESETS:
        body=client.get('/api/operations/queue',params={'q':sid,'preset':preset['key']}).json()
        assert body['total']==1 and body['preset']['key']==preset['key']
        scenario=Scenario.model_validate(next(p['scenario'] for p in profile['assumption_options'] if p['key']==preset['key']))
        expected=readiness_projection(scenario,evaluate(scenario),operations.data()['as_of'])
        for key,value in expected.items():assert body['items'][0]['plan'][key]==value
    assert client.get('/api/operations/queue?preset=unrecognized').status_code==422
    assert client.get('/api/operations/queue?deadline_scope=unrecognized').status_code==422


def test_queue_never_substitutes_saved_plan_for_selected_preset(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'saved.sqlite3'))
    sid='d71d863e5ef30d94e440c11be17dcd8f'
    profile=operations.workspace(sid)
    ready=next(p['scenario'] for p in profile['assumption_options'] if p['key']=='ready')
    assert client.post('/api/operations/cases',json={'scenario':ready}).status_code==200
    row=client.get('/api/operations/queue',params={'q':sid,'preset':'trend','status':'saved'}).json()['items'][0]
    assert row['has_saved_plan'] and row['latest_plan']['base_late_orders']==0
    assert row['plan']['base_late_orders']==1 and row['plan']['stock_basis']=='assumed'


def test_stale_projection_is_rejected_and_missing_risk_stays_unknown(tmp_path,monkeypatch):
    monkeypatch.setenv('OLIST_CASE_DB',str(tmp_path/'stale.sqlite3'))
    operations.queue_projections.cache_clear()
    try:
        with monkeypatch.context() as scoped:
            scoped.setattr(operations,'projection_signature',lambda root:'changed-source')
            assert operations.queue_projections()=={}
            response=client.get('/api/operations/queue?status=missing&limit=3').json()
            assert not response['projection_available'] and response['total']==518
            assert all(row['plan'] is None for row in response['items'])
    finally:operations.queue_projections.cache_clear()
    assert operations.queue_projections()


def test_projection_counts_are_from_original_cutoff_safe_order_ids():
    raw=operations.data()
    evidence=json.loads((ROOT/'artifacts/operations_assumptions.json').read_text(encoding='utf-8'))
    sid=next(k for k,v in operations.queue_deadlines().items() if v['overdue_orders'] and v['upcoming_orders'])
    scenario=make_assumed_scenario(Scenario.model_validate(raw['profiles'][sid]['scenario']),'trend',evidence)
    result=evaluate(scenario);projection=readiness_projection(scenario,result,raw['as_of'])
    assert projection['overdue_orders']+projection['upcoming_orders']==projection['orders']
    assert projection['base_late_orders']>=projection['overdue_orders']
    assert projection['upcoming_base_late_orders']==projection['base_late_orders']-projection['overdue_orders']
