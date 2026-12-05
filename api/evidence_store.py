"""Versioned database read models in cloud; local files remain an offline option."""
from functools import lru_cache,wraps
from hashlib import sha256
from pathlib import Path
from threading import RLock
import json
import time
from .repository import repository,backend_name,database_url,StorageUnavailable

ROOT=Path(__file__).resolve().parents[1]
ASSETS=('operations_data.json','operations_assumptions.json','operations_scenario_results.json')
_state={}
_lock=RLock()


def clear_cache():
    with _lock:_state.clear()


def bundle():
    if backend_name()!='postgresql':return None
    key=sha256(database_url().encode()).hexdigest()
    with _lock:
        if _state.get('key')==key and time.monotonic()<_state.get('expires',0):return _state['bundle']
        with repository() as repo:
            # Revalidate the small active pointer, not all 9 MB of unchanged data.
            cached=_state.get('bundle') if _state.get('key')==key else None
            if cached and repo.evidence_version()==cached['dataset_id']:
                _state['expires']=time.monotonic()+60
                return cached
            rows=repo.evidence_assets()
        if not rows:raise StorageUnavailable('ยังไม่มี Dataset ที่เผยแพร่ใน Supabase ให้รัน ingest-data ก่อนใช้งาน')
        first=rows[0];files={};parsed={}
        manifest=first['asset_manifest']
        for row in rows:
            name=row['asset_name'];raw=row['content'].encode('utf-8')
            digest=sha256(raw).hexdigest()
            if name not in ASSETS or row['dataset_id']!=first['dataset_id'] or digest!=row['sha256'] or digest!=manifest.get(name):
                raise StorageUnavailable('ข้อมูล Dataset ใน Supabase ไม่ผ่านการตรวจ hash กรุณาเผยแพร่ชุดข้อมูลใหม่')
            files[name]=raw
            try:parsed[name]=json.loads(raw)
            except (ValueError,UnicodeError):raise StorageUnavailable('ข้อมูล Dataset ใน Supabase ไม่ใช่ JSON ที่ถูกต้อง') from None
            if not isinstance(parsed[name],dict):raise StorageUnavailable('Dataset read model ต้องเป็น JSON object')
        if set(files)!=set(ASSETS):raise StorageUnavailable('Dataset ใน Supabase ยังไม่ครบทั้งสาม read models')
        result={'dataset_id':first['dataset_id'],'imported_at':first['imported_at'].isoformat(),
                'history_cutoff':first['history_cutoff'],'source_manifest':first['source_manifest'],'files':files,'parsed':parsed}
        _state.update(key=key,expires=time.monotonic()+60,bundle=result)
        return result


def token():
    current=bundle()
    return ('postgresql',current['dataset_id']) if current else ('files',)


def evidence_cache(function):
    @lru_cache(maxsize=2)
    def cached(version):return function()
    @wraps(function)
    def wrapped():return cached(token())
    wrapped.cache_clear=cached.cache_clear
    return wrapped


def load_json(name,*,optional=False):
    if name not in ASSETS:raise ValueError('Unknown Operations read model')
    current=bundle()
    if current:return current['parsed'][name]
    path=ROOT/'artifacts'/name
    if not path.exists():
        if optional:return None
        raise StorageUnavailable('ไม่มีไฟล์ Operations ในเครื่อง ให้สร้างข้อมูลก่อนใช้งาน')
    return json.loads(path.read_text(encoding='utf-8'))


def projection_signature(root,file_signature):
    current=bundle()
    if not current:return file_signature(root)
    digest=sha256()
    names=['artifacts/operations_data.json','artifacts/operations_assumptions.json',
           'domain/operations.py','domain/assumptions.py','domain/queue_readiness.py']
    for name in names:
        raw=current['files'][Path(name).name] if name.startswith('artifacts/') else (Path(root)/name).read_bytes()
        digest.update(name.encode());digest.update(raw)
    return digest.hexdigest()


def info():
    current=bundle()
    if not current:return {'data_source':'local_files','dataset_id':None}
    source=current['source_manifest']
    return {'data_source':'supabase_postgresql','dataset_id':current['dataset_id'],
            'imported_at':current['imported_at'],'as_of':current['history_cutoff'],
            'source_tables':len(source['tables']),'source_rows':source['total_rows'],
            'tables':{name:{'rows':entry['rows'],'sha256':entry['sha256']} for name,entry in source['tables'].items()}}
