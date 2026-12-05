from contextlib import contextmanager
from datetime import datetime,timezone
from hashlib import sha256
from pathlib import Path
import csv
import json
import pytest
from fastapi.testclient import TestClient
from app import app
from api import evidence_store,operations
from api.repository import StorageUnavailable
from domain.queue_readiness import projection_signature
from ml.dataset_contract import TABLES,ASSETS
from ml.dataset_import import profile_source,release_inputs,geo_chunks

ROOT=Path(__file__).resolve().parents[1]


def asset_rows():
    content={name:(ROOT/'artifacts'/name).read_bytes() for name in ASSETS}
    hashes={name:sha256(raw).hexdigest() for name,raw in content.items()}
    original=json.loads((ROOT/'artifacts/dashboard.json').read_text(encoding='utf-8'))['manifest']
    source={'tables':{entry['file'][:-4]:{'rows':entry['rows'],'sha256':entry['sha256']} for entry in original},'total_rows':sum(entry['rows'] for entry in original)}
    return [{'dataset_id':'dataset-version-one','imported_at':datetime(2026,12,5,tzinfo=timezone.utc),
             'history_cutoff':'2017-11-17T00:00:00','source_manifest':source,'asset_manifest':hashes,
             'asset_name':name,'content':raw.decode('utf-8'),'sha256':hashes[name]} for name,raw in content.items()]


def use_database(monkeypatch,rows):
    class DatasetRepo:
        def evidence_assets(self):return rows
        def evidence_version(self):return rows[0]['dataset_id'] if rows else None
        def cases(self,**kwargs):return []
    @contextmanager
    def fake_repository():yield DatasetRepo()
    monkeypatch.setenv('DATABASE_URL','postgresql://test:fake@database.invalid:6543/postgres')
    monkeypatch.setattr(evidence_store,'repository',fake_repository)
    monkeypatch.setattr(operations,'repository',fake_repository)


def test_cloud_data_matches_local_queue_profile_and_evaluation_without_reading_artifact_files(monkeypatch):
    client=TestClient(app)
    baseline=client.get('/api/operations/queue?deadline_scope=not_overdue&limit=3').json()
    sid=baseline['items'][0]['seller_id']
    profile=client.get('/api/operations/sellers/'+sid).json()
    scenario=profile['assumption_options'][0]['scenario']
    evaluated=client.post('/api/operations/evaluate',json=scenario).json()
    rows=asset_rows();use_database(monkeypatch,rows)
    original_read=Path.read_text
    def deny_artifacts(path,*args,**kwargs):
        if path.name in ASSETS:raise AssertionError('Cloud must not read a local evidence file')
        return original_read(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',deny_artifacts)
    assert client.get('/api/operations/queue?deadline_scope=not_overdue&limit=3').json()==baseline
    assert client.get('/api/operations/sellers/'+sid).json()==profile
    assert client.post('/api/operations/evaluate',json=scenario).json()==evaluated
    assert evidence_store.projection_signature(ROOT,projection_signature)==projection_signature(ROOT)
    metadata=client.get('/api/operations/dataset').json()
    assert metadata['data_source']=='supabase_postgresql'
    assert metadata['source_tables']==9 and metadata['source_rows']==1550922


def test_database_mode_never_falls_back_to_existing_local_files(monkeypatch):
    use_database(monkeypatch,[])
    response=TestClient(app).get('/api/operations/queue')
    assert response.status_code==503 and 'Dataset' in response.json()['detail']


def test_corrupt_database_asset_fails_before_any_results_are_shown(monkeypatch):
    rows=asset_rows();rows[0]['content']='{}'
    use_database(monkeypatch,rows)
    response=TestClient(app).get('/api/operations/dataset')
    assert response.status_code==503 and 'hash' in response.json()['detail']


def test_incomplete_database_release_is_rejected(monkeypatch):
    rows=asset_rows()[:2];use_database(monkeypatch,rows)
    with pytest.raises(StorageUnavailable):evidence_store.bundle()


def test_expired_cache_checks_the_active_version_without_downloading_unchanged_assets(monkeypatch):
    rows=asset_rows();use_database(monkeypatch,rows)
    original=evidence_store.bundle()
    evidence_store._state['expires']=0
    # Once a release is cached, only its active pointer needs revalidation.
    rows[0]['content']='invalid if downloaded again'
    assert evidence_store.bundle() is original
    assert evidence_store._state['expires']>0
    # Removing the active release must still fail closed, even with cached data.
    rows.clear();evidence_store._state['expires']=0
    with pytest.raises(StorageUnavailable):evidence_store.bundle()


def test_new_active_release_invalidates_derived_api_caches(monkeypatch):
    rows=asset_rows();use_database(monkeypatch,rows)
    old=operations.data()['summary']['units']
    replacement=json.loads(rows[0]['content']);replacement['summary']['units']=old+1
    raw=json.dumps(replacement,ensure_ascii=False)
    hashes=dict(rows[0]['asset_manifest']);hashes[rows[0]['asset_name']]=sha256(raw.encode()).hexdigest()
    rows[0]['content']=raw;rows[0]['sha256']=hashes[rows[0]['asset_name']]
    for row in rows:row['dataset_id']='dataset-version-two';row['asset_manifest']=hashes
    evidence_store.clear_cache()
    assert operations.data()['summary']['units']==old+1
    # The old signed projections are now stale, and must not supply risk numbers.
    assert operations.queue_projections()=={}


def test_csv_profile_retains_duplicate_review_rows_multiline_text_and_exact_money(tmp_path):
    for table,columns in TABLES.items():
        with (tmp_path/(table+'.csv')).open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=columns);writer.writeheader()
            row=dict.fromkeys(columns,'1')
            if 'review_comment_message' in row:row['review_comment_message']='first line\nsecond line'
            for field in ('price','freight_value','payment_value'):
                if field in row:row[field]='0.10'
            writer.writerow(row);writer.writerow(row)
    result=profile_source(tmp_path)
    assert result['total_rows']==18
    assert result['tables']['olist_order_reviews_dataset']['rows']==2
    assert result['tables']['olist_order_items_dataset']['money_totals']['price']=='0.20'


def test_mismatched_csv_source_cannot_publish_local_read_models():
    original=json.loads((ROOT/'artifacts/dashboard.json').read_text(encoding='utf-8'))['manifest']
    source={'tables':{row['file'][:-4]:{'file':row['file'],'rows':row['rows'],'sha256':row['sha256']} for row in original}}
    source['tables']['olist_orders_dataset']['sha256']='0'*64
    with pytest.raises(ValueError,match='differs from the source'):release_inputs(source)


def test_geolocation_chunks_preserve_duplicate_rows_unicode_precision_and_resume(tmp_path):
    import io
    path=tmp_path/'olist_geolocation_dataset.csv'
    rows=[['00123','-23.123456789','-46.987654321','São "José", centro\nlinha','SP']]*3
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(TABLES['olist_geolocation_dataset']);writer.writerows(rows)
    chunks=list(geo_chunks(path,batch_size=2))
    assert [count for raw,count in chunks]==[2,1]
    assert [row for raw,count in chunks for row in csv.reader(io.StringIO(raw.decode()))]==rows
    resumed=list(geo_chunks(path,skip=2,batch_size=2))
    assert list(csv.reader(io.StringIO(resumed[0][0].decode())))==rows[2:]
