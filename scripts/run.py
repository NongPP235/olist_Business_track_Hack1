"""Local entry point supporting the verified bundled Python and isolated installs."""
from pathlib import Path
import os
import sys
ROOT=Path(__file__).resolve().parents[1]
# Use the same ML package versions that produced the fitted artifacts.
for path in [ROOT/'.web_deps',ROOT.parent/'.notebook_deps',ROOT.parent/'.analysis_deps',ROOT]:
    if path.exists():sys.path.insert(0,str(path))
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
os.environ.setdefault('MPLBACKEND','Agg')
os.chdir(ROOT)

if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'serve'
    if mode=='serve':
        from dotenv import load_dotenv
        load_dotenv(ROOT/'.env',override=False)
        import uvicorn
        uvicorn.run('api.main:app',host='127.0.0.1',port=8000)
    elif mode=='train':
        from ml.train import train
        train()
    elif mode=='evidence':
        from ml.loss_evidence import build
        build()
    elif mode=='operations':
        from ml.operations_data import build
        build()
    elif mode=='assumptions':
        from ml.assumption_data import build
        build()
    elif mode in ('configure-db','cloud-check','ingest-data'):
        import runpy
        sys.argv=[sys.argv[0],*sys.argv[2:]]
        script={'configure-db':'configure_supabase.py','cloud-check':'cloud_check.py','ingest-data':'ingest_olist.py'}[mode]
        runpy.run_path(str(ROOT/'scripts'/script),run_name='__main__')
    elif mode=='test':
        import pytest
        raise SystemExit(pytest.main(['tests','-q','--junitxml=artifacts/test-results.xml']))
    elif mode=='graph':
        import runpy
        runpy.run_path(str(ROOT/'scripts/build_graph.py'),run_name='__main__')
    elif mode=='freeze':
        from importlib.metadata import distribution
        from packaging.requirements import Requirement
        from packaging.utils import canonicalize_name
        pending=[Requirement(line) for line in (ROOT/'requirements.txt').read_text().splitlines() if line.strip() and not line.startswith('#')]
        locked={}
        while pending:
            requirement=pending.pop()
            if requirement.marker and not requirement.marker.evaluate({'extra':''}):continue
            name=canonicalize_name(requirement.name)
            if name in locked:continue
            dist=distribution(requirement.name)
            locked[name]=dist.version
            pending.extend(Requirement(r) for r in (dist.requires or []))
        (ROOT/'requirements-lock.txt').write_text('\n'.join(f'{k}=={v}' for k,v in sorted(locked.items()))+'\n',encoding='utf-8')
        print(f'Locked {len(locked)} packages from the tested runtime.')
    else:
        raise SystemExit('Modes: serve | train | evidence | operations | assumptions | configure-db | cloud-check | ingest-data | test | graph | freeze')
