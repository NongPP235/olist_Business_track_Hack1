from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest
from fastapi.testclient import TestClient
from app import app
from api.operations import example
from api.repository import Repository,StorageUnavailable,repository

ROOT=Path(__file__).resolve().parents[1]


def test_cloud_health_validates_evidence_and_local_storage():
    response=TestClient(app).get('/api/health')
    assert response.status_code==200
    assert response.json()=={'status':'ok','mode':'shared_demo','database':'sqlite','as_of':'2017-11-17T00:00:00','data_source':'local_files','dataset_id':None}
    assert response.headers['cache-control']=='no-store'


def test_vercel_never_silently_creates_a_sqlite_database(monkeypatch):
    monkeypatch.setenv('VERCEL','1')
    response=TestClient(app).get('/api/operations/queue')
    assert response.status_code==503 and 'DATABASE_URL' in response.json()['detail']


def test_shared_demo_save_and_observations_are_visible_to_another_client():
    a,b=TestClient(app),TestClient(app)
    saved=a.post('/api/operations/cases',json={'scenario':example()})
    assert saved.status_code==200
    case_id=saved.json()['id']
    assert b.get('/api/operations/cases/'+case_id).json()['result']['finance']['seller_loss_brl']==56
    assert b.post(f'/api/operations/cases/{case_id}/observations',json={'order_id':'B-002','prep_minutes':12,'handoff_at':'2017-11-24T12:30:00'}).status_code==200
    observation=a.get(f'/api/operations/cases/{case_id}/observations').json()['items'][0]
    assert observation['prep_minutes']==12 and observation['handoff_at']=='2017-11-24T12:30:00'
    assert b.get('/api/operations/cases').json()['items'][0]['id']==case_id


@pytest.mark.parametrize('path',['/api/overview','/api/sellers','/api/loss/evidence','/api/simulate','/graph/graph.html','/docs'])
def test_cloud_exposes_only_the_operations_api(path):
    assert TestClient(app).get(path).status_code==404


class RecordingConnection:
    def __init__(self,rows=()):self.calls=[];self.rows=rows
    def execute(self,sql,params=()):self.calls.append((sql,params));return self
    def fetchall(self):return self.rows
    def fetchone(self):return self.rows[0] if self.rows else None
    def __enter__(self):return self
    def __exit__(self,*args):return False


def test_postgres_binds_jsonb_and_untrusted_text_separately():
    from psycopg.types.json import Jsonb
    db=RecordingConnection();repo=Repository(db,'postgresql')
    title="แผนร้านค้า '); DROP TABLE scenarios; --"
    payload={'orders':[{'destination_state':'SP'}],'missing':None}
    repo.insert_case(dict(id='one',title=title,seller_id=None,created_at='2017-11-17T00:00:00Z',version='test',payload=payload,result={'summary':{}}))
    sql,params=db.calls[0]
    assert 'olist_app.scenarios' in sql and title not in sql and '%s' in sql
    assert params[1]==title and isinstance(params[5],Jsonb) and params[5].obj==payload
    repo.case("one' OR 1=1 --")
    assert db.calls[-1][1]==("one' OR 1=1 --",)


def test_postgres_native_json_and_timestamps_keep_the_api_contract():
    row={'id':'one','created_at':datetime(2026,12,5,tzinfo=timezone.utc),'handoff_at':'2017-11-24T12:30:00','payload':{'orders':[]},'result':{'summary':{'units':0}}}
    repo=Repository(RecordingConnection([row]),'postgresql')
    record=repo.case('one')
    assert record['created_at']=='2026-12-05T00:00:00+00:00'
    assert record['payload']=={'orders':[]} and record['result']['summary']['units']==0
    assert record['handoff_at']=='2017-11-24T12:30:00'
    assert isinstance(row['created_at'],datetime)  # no mutation of driver-owned rows


def test_pooler_driver_disables_prepared_statements_and_defaults_to_ssl(monkeypatch):
    import psycopg
    captured={}
    monkeypatch.setenv('DATABASE_URL','postgresql://postgres.project:fake-password@database.invalid:6543/postgres')
    def connect(uri,**kwargs):captured.update(kwargs);return RecordingConnection()
    monkeypatch.setattr(psycopg,'connect',connect)
    with repository() as repo:repo.check()
    assert captured['prepare_threshold'] is None
    assert captured['sslmode']=='require' and captured['connect_timeout']==10


def test_database_failures_do_not_expose_credentials_or_fall_back(monkeypatch):
    import psycopg
    secret='never-expose-this-password'
    monkeypatch.setenv('DATABASE_URL',f'postgresql://user:{secret}@database.invalid:6543/postgres')
    def fail(*args,**kwargs):raise psycopg.OperationalError(f'Connection failed: {secret}')
    monkeypatch.setattr(psycopg,'connect',fail)
    response=TestClient(app).get('/api/operations/cases')
    assert response.status_code==503 and secret not in response.text and 'database.invalid' not in response.text


def test_cloud_import_does_not_load_training_libraries():
    command="import sys; sys.path.insert(0,'.web_deps'); import app; assert not any(x in sys.modules for x in ('sklearn','pandas','matplotlib','graphify')); print('cloud import ok')"
    result=subprocess.run([sys.executable,'-c',command],cwd=ROOT,capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_supabase_readonly_integration_when_explicit_test_project_is_configured(monkeypatch):
    uri=os.environ.get('OLIST_TEST_DATABASE_URL')
    if not uri:pytest.skip('No dedicated Supabase test connection; actual cloud integration is pending')
    monkeypatch.setenv('DATABASE_URL',uri)
    with repository() as repo:repo.check()
