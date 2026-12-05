"""Lossless source COPY and atomic publication of the same frozen Operations read models."""
from datetime import datetime,timezone
from decimal import Decimal
from hashlib import sha256,file_digest
from pathlib import Path
import csv
import json
import io
from itertools import islice
from .dataset_contract import TABLES,ASSETS

ROOT=Path(__file__).resolve().parents[1]


def profile_source(source):
    source=Path(source);tables={}
    for table,columns in TABLES.items():
        path=source/(table+'.csv')
        if not path.is_file():raise ValueError('Missing CSV: '+path.name)
        with path.open('rb') as stream:digest=file_digest(stream,'sha256').hexdigest()
        rows=0;money={key:Decimal(0) for key in ('price','freight_value','payment_value') if key in columns}
        with path.open(encoding='utf-8-sig',newline='') as stream:
            reader=csv.DictReader(stream)
            if reader.fieldnames!=columns:raise ValueError('Unexpected columns: '+path.name)
            for row in reader:
                if None in row or any(value is None for value in row.values()):raise ValueError('Malformed CSV row: '+path.name)
                rows+=1
                for key in money:money[key]+=Decimal(row[key])
        tables[table]={'file':path.name,'rows':rows,'bytes':path.stat().st_size,'sha256':digest,
                       'columns':columns,'money_totals':{key:str(value) for key,value in money.items()}}
    return {'tables':tables,'total_rows':sum(r['rows'] for r in tables.values()),'total_bytes':sum(r['bytes'] for r in tables.values())}


def release_inputs(source_manifest,root=ROOT):
    root=Path(root)
    training=json.loads((root/'artifacts/dashboard.json').read_text(encoding='utf-8'))
    known={item['file']:item for item in training['manifest']}
    for table,item in source_manifest['tables'].items():
        original=known.get(item['file'])
        if not original or original['sha256']!=item['sha256'] or original['rows']!=item['rows']:
            raise ValueError('CSV differs from the source used to build the local model/read models: '+table)
    assets={name:(root/'artifacts'/name).read_bytes() for name in ASSETS}
    parsed={name:json.loads(raw) for name,raw in assets.items()}
    operations=parsed['operations_data.json'];assumptions=parsed['operations_assumptions.json'];projections=parsed['operations_scenario_results.json']
    from domain.queue_readiness import projection_signature
    if not all(operations['checks'].values()) or projections['queue_projection_signature']!=projection_signature(root):
        raise ValueError('Local Operations evidence is stale; rebuild before publishing')
    if operations['as_of']!=assumptions['cutoff'] or operations['as_of']!=projections['history_cutoff']:
        raise ValueError('Evidence cutoffs do not match')
    hashes={name:sha256(raw).hexdigest() for name,raw in assets.items()}
    material={'source':{name:r['sha256'] for name,r in source_manifest['tables'].items()},'assets':hashes}
    dataset_id=sha256(json.dumps(material,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return {'dataset_id':dataset_id,'assets':assets,'asset_manifest':hashes,'history_cutoff':operations['as_of']}


def source_counts(db):
    from psycopg import sql
    query=sql.SQL(' UNION ALL ').join(sql.SQL('SELECT {} AS name,count(*) AS rows FROM {}.{}').format(
        sql.Literal(table),sql.Identifier('olist_source'),sql.Identifier(table)) for table in TABLES)
    return dict(db.execute(query).fetchall())


def _matching_source(previous,current):
    return set(previous.get('tables',{}))==set(current['tables']) and all(
        previous['tables'][name]['sha256']==entry['sha256'] and previous['tables'][name]['rows']==entry['rows']
        for name,entry in current['tables'].items())


def geo_chunks(path,*,skip=0,batch_size=25000):
    """All geolocation values are non-null; quote every field without deduplication."""
    with Path(path).open(encoding='utf-8-sig',newline='') as stream:
        reader=csv.reader(stream)
        if next(reader)!=TABLES['olist_geolocation_dataset']:raise ValueError('Unexpected geolocation columns')
        remaining=islice(reader,skip,None)
        while rows:=list(islice(remaining,batch_size)):
            output=io.StringIO(newline='')
            csv.writer(output,quoting=csv.QUOTE_ALL,lineterminator='\n').writerows(rows)
            yield output.getvalue().encode('utf-8'),len(rows)


def _checkpoint(db,table,entry,rows):
    db.execute('''INSERT INTO olist_app.source_import_progress(table_name,source_sha256,expected_rows,imported_rows)
        VALUES(%s,%s,%s,%s) ON CONFLICT(table_name) DO UPDATE SET imported_rows=EXCLUDED.imported_rows,updated_at=now()''',
        (table,entry['sha256'],entry['rows'],rows))


def import_and_publish(uri,source,*,root=ROOT,max_database_mib=450,progress=print):
    """Checkpoint raw imports; publish a release only after all nine tables validate."""
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import conninfo_to_dict
    from psycopg.types.json import Jsonb
    source=Path(source);root=Path(root)
    manifest=profile_source(source);release=release_inputs(manifest,root)
    options=conninfo_to_dict(uri)
    report={'dataset_id':release['dataset_id'],'history_cutoff':release['history_cutoff'],
            'source_manifest':manifest,'raw_rows_copied':0,'source_reused':False,'published':False}
    with psycopg.connect(uri,prepare_threshold=None,connect_timeout=10,sslmode=options.get('sslmode','require'),autocommit=True) as db:
        db.execute("SET statement_timeout='180s'")
        size=db.execute('SELECT pg_database_size(current_database())').fetchone()[0]
        report['database_bytes_before']=size
        relations=['olist_source.'+table for table in TABLES]+['olist_app.'+name for name in
            ('dataset_releases','dataset_assets','active_dataset','source_import_progress')]
        missing=db.execute('SELECT count(*) FROM unnest(%s::text[]) AS t(name) WHERE to_regclass(name) IS NULL',(relations,)).fetchone()[0]
        if missing:
            migration=(root/'supabase/migrations/202612050002_olist_dataset.sql').read_text(encoding='utf-8')
            db.execute(migration,prepare=False)
        progress(json.dumps({'stage':'source_schema_ready'}))
        counts=source_counts(db)
        prior=db.execute('SELECT source_manifest FROM olist_app.dataset_releases ORDER BY imported_at DESC LIMIT 1').fetchone()
        checkpoints={name:(digest,expected,loaded) for name,digest,expected,loaded in db.execute(
            'SELECT table_name,source_sha256,expected_rows,imported_rows FROM olist_app.source_import_progress').fetchall()}
        if prior:
            if not _matching_source(prior[0],manifest) or any(counts[name]!=entry['rows'] for name,entry in manifest['tables'].items()):
                raise ValueError('Existing published source differs; preserved without replacement')
            report['source_reused']=True
            progress(json.dumps({'stage':'existing_source_reused','rows':sum(counts.values())}))
        else:
            for table,entry in manifest['tables'].items():
                mark=checkpoints.get(table)
                if mark and mark[:2]!=(entry['sha256'],entry['rows']):raise ValueError('Import checkpoint differs from source: '+table)
                if counts[table]!=(mark[2] if mark else 0):raise ValueError('Untracked source rows were preserved: '+table)
            # A failed, unpublished all-table transaction can leave only empty pages.
            # Reclaim only our nine tables after checking every one contains zero rows.
            if not any(counts.values()) and not any(mark[2] for mark in checkpoints.values()):
                with db.transaction():
                    db.execute("SET LOCAL lock_timeout='15s'")
                    db.execute(sql.SQL('LOCK TABLE {} IN ACCESS EXCLUSIVE MODE').format(sql.SQL(',').join(sql.Identifier('olist_source',name) for name in TABLES)))
                    if any(source_counts(db).values()):raise ValueError('Source changed while reclaiming empty import storage')
                    db.execute(sql.SQL('TRUNCATE {}').format(sql.SQL(',').join(sql.Identifier('olist_source',name) for name in TABLES)))
                size=db.execute('SELECT pg_database_size(current_database())').fetchone()[0]
                report['empty_unpublished_storage_reclaimed']=True
            remaining=sum(entry['bytes']*(1-counts[name]/max(1,entry['rows'])) for name,entry in manifest['tables'].items())
            if size+remaining*2.5+sum(map(len,release['assets'].values()))*2>max_database_mib*1024**2:
                raise ValueError('Estimated database size exceeds the configured limit; source rows were not replaced')
            for table,columns in TABLES.items():
                entry=manifest['tables'][table];loaded=counts[table]
                if loaded==entry['rows']:continue
                if table!='olist_geolocation_dataset' and loaded:
                    raise ValueError('Unexpected partial non-geolocation table; preserved: '+table)
                header=table!='olist_geolocation_dataset'
                statement=sql.SQL('COPY {}.{} ({}) FROM STDIN WITH (FORMAT CSV,HEADER {},ENCODING \'UTF8\')').format(
                    sql.Identifier('olist_source'),sql.Identifier(table),sql.SQL(',').join(map(sql.Identifier,columns)),sql.SQL('TRUE' if header else 'FALSE'))
                if header:
                    with db.transaction():
                        db.execute("SET LOCAL statement_timeout='180s'")
                        db.execute("SET LOCAL lock_timeout='15s'; SET LOCAL idle_in_transaction_session_timeout='90s'")
                        db.execute("SELECT pg_advisory_xact_lock(hashtext('olist_dataset_import'))")
                        if db.execute(sql.SQL('SELECT count(*) FROM {}.{}').format(sql.Identifier('olist_source'),sql.Identifier(table))).fetchone()[0]!=0:
                            raise ValueError('Another import changed the source table')
                        checksum=sha256()
                        with (source/(table+'.csv')).open('rb') as stream,db.cursor() as cursor:
                            with cursor.copy(statement) as copy:
                                while block:=stream.read(256*1024):checksum.update(block);copy.write(block)
                        if checksum.hexdigest()!=entry['sha256']:raise ValueError('Source changed during import: '+table)
                        _checkpoint(db,table,entry,entry['rows'])
                    report['raw_rows_copied']+=entry['rows']
                else:
                    for raw,count in geo_chunks(source/(table+'.csv'),skip=loaded):
                        with db.transaction():
                            db.execute("SET LOCAL statement_timeout='120s'")
                            db.execute("SET LOCAL lock_timeout='15s'; SET LOCAL idle_in_transaction_session_timeout='90s'")
                            db.execute("SELECT pg_advisory_xact_lock(hashtext('olist_dataset_import'))")
                            mark=db.execute('SELECT imported_rows FROM olist_app.source_import_progress WHERE table_name=%s',(table,)).fetchone()
                            if (mark[0] if mark else 0)!=loaded:raise ValueError('Another import changed the geolocation checkpoint')
                            with db.cursor() as cursor:
                                with cursor.copy(statement) as copy:copy.write(raw)
                            _checkpoint(db,table,entry,loaded+count)
                        loaded+=count;report['raw_rows_copied']+=count
                        if loaded%250000==0:progress(json.dumps({'table':table,'rows_committed':loaded}))
                    with (source/(table+'.csv')).open('rb') as stream:
                        if file_digest(stream,'sha256').hexdigest()!=entry['sha256']:raise ValueError('Geolocation source changed during import; release not published')
                progress(json.dumps({'table':table,'rows_committed':entry['rows']},ensure_ascii=False))
        with db.transaction():
            db.execute("SET LOCAL statement_timeout='180s'")
            db.execute("SET LOCAL lock_timeout='15s'; SET LOCAL idle_in_transaction_session_timeout='90s'")
            db.execute("SELECT pg_advisory_xact_lock(hashtext('olist_dataset_import'))")
            counts=source_counts(db)
            if any(counts[name]!=entry['rows'] for name,entry in manifest['tables'].items()):
                raise ValueError('Database row counts do not match the original CSVs')
            report['row_counts']=counts
            totals={}
            for table,entry in manifest['tables'].items():
                for column,total in entry['money_totals'].items():
                    value=db.execute(sql.SQL('SELECT sum({}) FROM {}.{}').format(sql.Identifier(column),sql.Identifier('olist_source'),sql.Identifier(table))).fetchone()[0]
                    if value!=Decimal(total):raise ValueError('Monetary sum mismatch: '+table+'.'+column)
                    totals[table+'.'+column]=str(value)
            report['money_totals']=totals
            report['duplicate_review_ids_retained']=db.execute('SELECT count(*)-count(DISTINCT review_id) FROM olist_source.olist_order_reviews_dataset').fetchone()[0]
            report['geolocation_zip_prefixes']=db.execute('SELECT count(DISTINCT geolocation_zip_code_prefix) FROM olist_source.olist_geolocation_dataset').fetchone()[0]
            report['untranslated_product_categories']=db.execute('''SELECT count(DISTINCT p.product_category_name)
                FROM olist_source.olist_products_dataset p LEFT JOIN olist_source.product_category_name_translation t USING(product_category_name)
                WHERE p.product_category_name IS NOT NULL AND t.product_category_name IS NULL''').fetchone()[0]
            # All enforced source foreign keys must validate before a release is visible.
            db.execute('SET CONSTRAINTS ALL IMMEDIATE')
            db.execute('''INSERT INTO olist_app.dataset_releases(dataset_id,history_cutoff,source_manifest,asset_manifest)
                VALUES(%s,%s,%s,%s) ON CONFLICT(dataset_id) DO NOTHING''',
                (release['dataset_id'],release['history_cutoff'],Jsonb(manifest),Jsonb(release['asset_manifest'])))
            for name,raw in release['assets'].items():
                db.execute('''INSERT INTO olist_app.dataset_assets(dataset_id,asset_name,content,sha256)
                    VALUES(%s,%s,%s,%s) ON CONFLICT(dataset_id,asset_name) DO NOTHING''',
                    (release['dataset_id'],name,raw.decode('utf-8'),release['asset_manifest'][name]))
            # Verify full UTF-8 content on the server instead of holding the
            # publication lock while downloading the same 9 MB over the pooler.
            actual=db.execute('''SELECT asset_name,encode(sha256(convert_to(content,'UTF8')),'hex'),sha256
                FROM olist_app.dataset_assets WHERE dataset_id=%s''',(release['dataset_id'],)).fetchall()
            if len(actual)!=len(ASSETS) or any(computed!=release['asset_manifest'][name] or digest!=release['asset_manifest'][name] for name,computed,digest in actual):
                raise ValueError('Published read models differ from local bytes; transaction rolled back')
            db.execute('''INSERT INTO olist_app.active_dataset(id,dataset_id) VALUES(1,%s)
                ON CONFLICT(id) DO UPDATE SET dataset_id=EXCLUDED.dataset_id''',(release['dataset_id'],))
        report['published']=True
        report['database_bytes_after']=db.execute('SELECT pg_database_size(current_database())').fetchone()[0]
    report['verified_at']=datetime.now(timezone.utc).isoformat()
    report['saved_plans_unchanged']=True
    return report
