"""Import nine original Olist CSVs and publish database read models; dry run by default."""
from pathlib import Path
import argparse
import json
import os
import sys

ROOT=Path(__file__).resolve().parents[1]
for path in [ROOT/'.web_deps',ROOT.parent/'.notebook_deps',ROOT.parent/'.analysis_deps',ROOT]:
    if path.exists():sys.path.insert(0,str(path))
from dotenv import load_dotenv
load_dotenv(ROOT/'.env',override=False)
from ml.dataset_import import profile_source,release_inputs,import_and_publish
from api.repository import database_url,StorageUnavailable


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--max-database-mib',type=int,default=450)
    args=parser.parse_args()
    source=args.source or os.environ.get('OLIST_DATA_DIR')
    if not source:
        from ml.loss_evidence import DEFAULT_SOURCE
        source=DEFAULT_SOURCE
    try:
        if args.apply:
            uri=database_url()
            if not uri:raise ValueError('Set the backend DATABASE_URL in the ignored .env first')
            report=import_and_publish(uri,source,max_database_mib=args.max_database_mib,progress=lambda message:print(message,flush=True))
            target=ROOT/'artifacts/supabase_dataset_import_report.json'
        else:
            manifest=profile_source(source);release=release_inputs(manifest)
            report={'dry_run':True,'dataset_id':release['dataset_id'],'history_cutoff':release['history_cutoff'],
                    'source_manifest':manifest,'asset_manifest':release['asset_manifest'],'source_matches_local_training':True}
            target=ROOT/'artifacts/supabase_dataset_preflight.json'
        target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps({key:value for key,value in report.items() if key!='source_manifest'},ensure_ascii=False,indent=2))
        return 0
    except (ValueError,OSError,StorageUnavailable) as error:
        # These are controlled messages; no database URI or source contents are printed.
        print(str(error));return 1
    except Exception as error:
        print(json.dumps({'status':'failed','error_type':type(error).__name__,'sqlstate':getattr(error,'sqlstate',None),'credentials_printed':False}))
        return 1


if __name__=='__main__':raise SystemExit(main())
