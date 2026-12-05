"""Explicit, atomic import of existing local plans; no raw CSV import or overwrites."""
from pathlib import Path
import argparse
import json
import os
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[1]
for path in [ROOT/'.web_deps',ROOT]:
    if path.exists():sys.path.insert(0,str(path))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env',override=False)
from api.repository import repository,StorageUnavailable


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=ROOT/'local_data/operations.sqlite3')
    parser.add_argument('--apply',action='store_true',help='Write to Supabase; without this flag only count local records.')
    args=parser.parse_args()
    source=args.source.resolve()
    if not source.is_file():parser.error('SQLite source file does not exist')
    # Read-only mode avoids accidentally creating or changing the source database.
    db=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    try:
        cases=[dict(r) for r in db.execute('SELECT * FROM scenarios ORDER BY created_at,id')]
        observations=[dict(r) for r in db.execute('SELECT * FROM observations ORDER BY recorded_at,id')]
    finally:db.close()
    print(json.dumps({'local_cases':len(cases),'local_observations':len(observations),'apply':args.apply}))
    if not args.apply:return 0
    if not os.environ.get('DATABASE_URL','').strip():parser.error('Set DATABASE_URL in the ignored backend .env before --apply')
    try:
        with repository() as repo:
            repo.check()
            # Abort the entire transaction on conflicts; preserve remote records.
            if any(repo.case(row['id']) for row in cases):
                raise StorageUnavailable('พบรหัสแผนซ้ำใน Supabase จึงยกเลิกการนำเข้าทั้งชุดโดยไม่เขียนทับ')
            for row in cases:
                row['payload']=json.loads(row['payload']);row['result']=json.loads(row['result'])
                repo.insert_case(row)
            for row in observations:repo.insert_observation(row)
    except StorageUnavailable as error:
        print(str(error));return 1
    print('Import committed. The local SQLite source is unchanged.')
    return 0


if __name__=='__main__':raise SystemExit(main())
