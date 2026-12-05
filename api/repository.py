"""Shared-demo persistence: Supabase PostgreSQL, or the existing local SQLite file."""
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import json
import os
import sqlite3
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[1]


class StorageUnavailable(RuntimeError):
    """Public error messages must never include a database URI or driver exception."""


def database_url():
    uri=os.environ.get('DATABASE_URL','').strip()
    markers=('[YOUR-DATABASE-PASSWORD]','[YOUR-PASSWORD]','[PROJECT-REF]','[POOLER-HOST]')
    if any(marker in unquote(uri).upper() for marker in markers):
        raise StorageUnavailable('DATABASE_URL ยังมีช่องตัวอย่าง กรุณาใส่รหัสผ่าน Database จริงใน .env หรือ Vercel Environment Variables')
    return uri


def backend_name():
    if database_url():return 'postgresql'
    if os.environ.get('VERCEL'):raise StorageUnavailable('ตั้ง DATABASE_URL ของ Backend ใน Vercel ก่อนใช้งาน')
    return 'sqlite'


class Repository:
    def __init__(self,db,backend):
        self.db=db;self.backend=backend
        self.prefix='olist_app.' if backend=='postgresql' else ''
        self.placeholder='%s' if backend=='postgresql' else '?'

    def _json(self,value):
        if self.backend=='postgresql':
            from psycopg.types.json import Jsonb
            return Jsonb(value,dumps=lambda obj:json.dumps(obj,ensure_ascii=False,allow_nan=False))
        return json.dumps(value,ensure_ascii=False,allow_nan=False)

    def _record(self,row):
        if row is None:return None
        record=dict(row)
        for name in ('payload','result'):
            if name in record and isinstance(record[name],str):record[name]=json.loads(record[name])
        for name in ('created_at','recorded_at','handoff_at'):
            if isinstance(record.get(name),datetime):record[name]=record[name].isoformat()
        return record

    def insert_case(self,record):
        columns=('id','title','seller_id','created_at','version','payload','result')
        values=[self._json(record[k]) if k in ('payload','result') else record[k] for k in columns]
        self.db.execute(f"INSERT INTO {self.prefix}scenarios ({','.join(columns)}) VALUES ({','.join([self.placeholder]*len(columns))})",values)

    def cases(self,*,seller_only=False):
        where=' WHERE seller_id IS NOT NULL' if seller_only else ''
        limit='' if seller_only else ' LIMIT 100'
        rows=self.db.execute(f'SELECT id,title,seller_id,created_at,version,result FROM {self.prefix}scenarios{where} ORDER BY created_at DESC,id DESC{limit}').fetchall()
        return [self._record(row) for row in rows]

    def case(self,case_id):
        return self._record(self.db.execute(f'SELECT * FROM {self.prefix}scenarios WHERE id={self.placeholder}',(case_id,)).fetchone())

    def insert_observation(self,record):
        columns=('id','case_id','order_id','recorded_at','prep_minutes','handoff_at','note')
        self.db.execute(f"INSERT INTO {self.prefix}observations ({','.join(columns)}) VALUES ({','.join([self.placeholder]*len(columns))})",[record[k] for k in columns])

    def observations(self,case_id):
        rows=self.db.execute(f'SELECT * FROM {self.prefix}observations WHERE case_id={self.placeholder} ORDER BY recorded_at,id',(case_id,)).fetchall()
        return [self._record(row) for row in rows]

    def check(self):
        self.db.execute(f'SELECT id FROM {self.prefix}scenarios LIMIT 0')
        self.db.execute(f'SELECT id FROM {self.prefix}observations LIMIT 0')

    def evidence_assets(self):
        if self.backend!='postgresql':raise StorageUnavailable('Dataset database access requires PostgreSQL')
        import psycopg
        try:
            return self.db.execute('''SELECT r.dataset_id,r.imported_at,r.history_cutoff,r.source_manifest,r.asset_manifest,
                                     a.asset_name,a.content,a.sha256
                                     FROM olist_app.active_dataset d
                                     JOIN olist_app.dataset_releases r ON r.dataset_id=d.dataset_id
                                     JOIN olist_app.dataset_assets a ON a.dataset_id=r.dataset_id
                                     WHERE d.id=1''').fetchall()
        except (psycopg.errors.UndefinedTable,psycopg.errors.InvalidSchemaName):
            raise StorageUnavailable('ยังไม่มีตาราง Dataset ใน Supabase ให้รัน migration และ ingest-data ก่อนใช้งาน') from None

    def evidence_version(self):
        if self.backend!='postgresql':raise StorageUnavailable('Dataset database access requires PostgreSQL')
        import psycopg
        try:
            row=self.db.execute('SELECT dataset_id FROM olist_app.active_dataset WHERE id=1').fetchone()
            return row['dataset_id'] if row else None
        except (psycopg.errors.UndefinedTable,psycopg.errors.InvalidSchemaName):
            raise StorageUnavailable('ยังไม่มีตาราง Dataset ใน Supabase ให้รัน migration และ ingest-data ก่อนใช้งาน') from None


@contextmanager
def repository():
    backend=backend_name()
    if backend=='postgresql':
        try:
            import psycopg
            from psycopg.rows import dict_row
            from psycopg.conninfo import conninfo_to_dict
        except ImportError:
            raise StorageUnavailable('ติดตั้ง PostgreSQL driver จาก requirements.txt ก่อนใช้งาน') from None
        try:
            uri=database_url()
            options=conninfo_to_dict(uri)
            if not options.get('dbname') or not options.get('host'):
                raise StorageUnavailable('DATABASE_URL ต้องเป็น PostgreSQL connection string จากหน้า Connect')
            kwargs={'connect_timeout':10,'prepare_threshold':None,'row_factory':dict_row}
            if 'sslmode' not in options:kwargs['sslmode']='require'
            with psycopg.connect(uri,**kwargs) as db:
                yield Repository(db,backend)
        except (psycopg.Error,ValueError):
            raise StorageUnavailable('เชื่อม Supabase ไม่สำเร็จ ตรวจ DATABASE_URL และรัน SQL migration ก่อนใช้งาน') from None
        return
    path=Path(os.environ.get('OLIST_CASE_DB',str(ROOT/'local_data/operations.sqlite3')))
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(path,timeout=10)
        db.row_factory=sqlite3.Row
        try:
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS scenarios (id TEXT PRIMARY KEY, title TEXT NOT NULL, seller_id TEXT, created_at TEXT NOT NULL, version TEXT NOT NULL, payload TEXT NOT NULL, result TEXT NOT NULL)')
                db.execute('CREATE TABLE IF NOT EXISTS observations (id TEXT PRIMARY KEY, case_id TEXT NOT NULL, order_id TEXT NOT NULL, recorded_at TEXT NOT NULL, prep_minutes REAL, handoff_at TEXT, note TEXT NOT NULL)')
                yield Repository(db,backend)
        finally:db.close()
    except (sqlite3.Error,OSError):
        raise StorageUnavailable('เปิดฐานข้อมูลในเครื่องไม่สำเร็จ ตรวจตำแหน่ง OLIST_CASE_DB') from None
