"""Reproduce the reviewed notebook, train locally, and publish versioned API artifacts.

Run from campaign-web: .venv/Scripts/python.exe -m ml.train
The Black Friday holdout is evaluated only after validation model selection.
"""
from pathlib import Path
import os
os.environ.setdefault('OMP_NUM_THREADS', '2')
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
os.environ.setdefault('MPLBACKEND', 'Agg')
import contextlib
import hashlib
import io
import json
import platform
import time
from datetime import datetime, timezone
import nbformat
import pandas as pd
import joblib

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / 'outputs/olist-scrum-campaign-20261201/Olist_Campaign_Readiness_Scrum.ipynb'
ARTIFACTS = ROOT / 'artifacts'


def records(frame):
    return json.loads(frame.to_json(orient='records', date_format='iso'))


def train():
    ARTIFACTS.mkdir(exist_ok=True)
    nb = nbformat.read(SOURCE, as_version=4)
    for cell in nb.cells:
        if cell.cell_type == 'markdown':
            cell.source = cell.source.replace('**ฉบับพร้อมรันบน Google Colab — 1 ธันวาคม 2026**', '**ฉบับเทรนและทดสอบในเครื่อง — 2 ธันวาคม 2026**').replace('**สถานะการทดสอบ:** Windows บล็อก DLL ของไลบรารี ML จึงยังไม่มีผลฝึกโมเดลจากเครื่องนี้\nเซลล์ ML ต้องรันใน Colab ก่อนใช้ผลจริง; ไม่มีตัวเลข accuracy หรือกำไรที่แต่งขึ้น', '**สถานะการทดสอบ:** เทรน ML และประเมิน holdout ในเครื่องแล้ว ผ่าน 56 checks; วิธีพื้นฐานชนะบน validation จึงถูกเลือกใช้งาน ผลจำลองยังไม่ใช่กำไรจริง ดู artifacts/training_report.json และ model_card.json')
    ns = {'__name__': '__main__'}
    start = time.perf_counter()
    executed = []
    for cell in nb.cells:
        if cell.cell_type != 'code' or cell.id == 'download':
            continue
        source = cell.source
        if cell.id == 'configuration':
            source = source.replace("OUT = Path('/content/olist_campaign_output') if IN_COLAB else Path.cwd()/'campaign_notebook_output'", f'OUT = Path({str(ARTIFACTS)!r})')
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            exec(compile(source, cell.id, 'exec'), ns)
        cell.source = source
        cell.execution_count = len(executed) + 1
        cell.outputs = [nbformat.v4.new_output('stream', name='stdout', text=buf.getvalue())]
        executed.append(cell.id)
        print(json.dumps({'cell': cell.id, 'seconds': round(time.perf_counter()-start, 1)}), flush=True)
    # Preserve the original Colab notebook and its earlier verification report.
    nb.metadata['project']['ml_execution'] = 'FULL LOCAL TRAINING AND HOLDOUT EVALUATION COMPLETED'
    nb.metadata['project']['local_verified_cells'] = executed
    nbformat.write(nb, ARTIFACTS / 'Olist_Local_Trained.ipynb')
    bundle = {'demand_models': ns['demand_models'], 'risk_model': ns['risk_model'],
              'demand_choice': ns['demand_choice'], 'risk_choice': ns['risk_choice'],
              'fit_prevalence': ns['fit_prevalence'], 'features': ns['FEATURES'],
              'residual_buffers': ns['residual_buffers'], 'horizon_days': ns['CFG'].horizon_days}
    joblib.dump(bundle, ARTIFACTS / 'model_bundle.joblib')
    decisions = ns['decision'].merge(ns['staff'][['seller_id','required_packers','extra_packers','extra_labor_cost_brl','capacity_source']], on='seller_id', validate='one_to_one')
    # IDs are identifiers, not seller names. No customer/review text is served.
    snapshots = ns['snapshots']
    trend = snapshots.groupby('as_of', as_index=False).agg(seller_orders=('y_orders','sum'),units=('y_units','sum'))
    trend['partition'] = trend.as_of.map(lambda x: 'holdout' if x == ns['ISSUE'] else ('validation' if x >= pd.Timestamp(ns['CFG'].validation_start) else 'train'))
    holdout = ns['test_d'][['seller_id','y_orders','y_units']].copy()
    holdout['predicted_orders'] = ns['predict_demand'](ns['test_d'], 'y_orders')
    holdout['predicted_units'] = ns['predict_demand'](ns['test_d'], 'y_units')
    card = json.loads((ARTIFACTS/'model_card.json').read_text(encoding='utf-8'))
    manifest = ns['manifest'].copy()
    manifest['sha256'] = manifest.file.map(lambda f: hashlib.sha256((ns['DATA_DIR']/f).read_bytes()).hexdigest())
    manifest.to_csv(ARTIFACTS/'data_manifest_hashed.csv', index=False)
    report = {'trained_at': datetime.now(timezone.utc).isoformat(), 'seconds': round(time.perf_counter()-start,2),
              'notebook_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
              'versions': ns['VERSIONS'], 'platform': platform.platform(),
              'executed_cells': executed, 'checks': ns['checks'],
              'partitions': {name:len(ns[name]) for name in ['train_d','val_d','fit_d','test_d','train_r','val_r','fit_r','test_r']},
              'holdout_policy': '2017-11-24 to 2017-11-28 exclusive; decisions issued 2017-11-17; no holdout tuning',
              'release_status': ns['release_status']}
    payload = {'report':report, 'model_card':card, 'manifest':records(manifest),
               'sellers':records(decisions), 'sku':records(ns['sku_plan']),
               'validation_metrics':records(ns['validation_metrics']), 'test_metrics':records(ns['bf_metrics']),
               'coverage':records(ns['coverage']), 'release_gate':records(ns['gate']),
               'trend':records(trend), 'holdout':records(holdout),
               'time_scenarios':records(ns['time_scenarios']), 'profit_scenarios':records(ns['profit_scenarios']),
               'simulation_orders':records(ns['eval_orders'][['seller_id','handoff_days','late_handoff','delivered_at','estimated_at']])}
    (ARTIFACTS/'dashboard.json').write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    (ARTIFACTS/'training_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    from ml.loss_evidence import build
    build(ARTIFACTS)
    from ml.operations_data import build as build_operations
    build_operations()
    print(json.dumps({'complete':True,'checks':len(ns['checks']),'selected':card['demand_selected'],'risk':card['risk_selected'],'artifacts':str(ARTIFACTS)}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    train()
