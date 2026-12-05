"""Read-only Supabase/packaging check; reads the ignored .env, never prints its URI."""
from pathlib import Path
import json
import os
import sys

ROOT=Path(__file__).resolve().parents[1]
for path in [ROOT/'.web_deps',ROOT]:
    if path.exists():sys.path.insert(0,str(path))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env',override=False)
from api.operations import data,assumption_data,queue_projections
from api.repository import repository,backend_name,StorageUnavailable
from api.evidence_store import info as dataset_info


def main():
    if not os.environ.get('DATABASE_URL','').strip():
        print('DATABASE_URL ยังว่าง: ใส่ Transaction pooler URI ใน .env ของ Backend ก่อน')
        return 1
    try:
        source=data()
        if not assumption_data() or not queue_projections():
            print('Operations evidence missing or source signatures differ. Rebuild and publish the dataset before deployment.')
            return 1
        with repository() as repo:repo.check()
    except StorageUnavailable as error:
        print(str(error))
        return 1
    metadata=dataset_info()
    print(json.dumps({'status':'ok','database':backend_name(),'as_of':source['as_of'],'check':'read_only',
                      'workspace':'shared_demo',**metadata}))
    return 0


if __name__=='__main__':raise SystemExit(main())
