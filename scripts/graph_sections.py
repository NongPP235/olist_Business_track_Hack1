"""Export internal feature graphs and navigation notes from the central Graphify graph.

This is a developer tool. It does not change the website or call external services.
"""
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import json

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'graphify-out'
PLAN='campaign-web/docs/OLIST_OPERATIONS_WORKSPACE_PLAN.md'
MODULE_MAP='campaign-web/docs/PROJECT_MODULE_MAP.md'

# Selection is by source evidence, not unstable community numbers. Cross-section
# neighbors are retained as boundary nodes; source locations remain unchanged.
SECTIONS=[
    ('data','Data and evidence',
     ['campaign-web/ml/loss_evidence.py','campaign-web/ml/operations_data.py','olist_insights_analysis.py','build_olist_report.py','retention_painpoints.py','shipping_wait_analysis.py','review_comment_analysis.py'],
     ['schema','asof','evidence','nine_table','data_flow'],
     'Implemented historical joins/evidence and received seller-order snapshot; actual inventory/status event reconciliation remains future work.'),
    ('models','Demand and historical risk models',
     ['campaign-web/ml/'],['model_protocol','training_pipeline','baseline','risk_selection','holdout'],
     'Existing local models/baselines. Operational per-order risk calibration is planned.'),
    ('api','Local FastAPI contracts',
     ['campaign-web/api/'],['api_contract','fastapi_boundary','local_api'],
     'Implemented local Operations evaluation, SQLite cases and observations; multiuser authorization remains planned.'),
    ('frontend','Website and design system',
     ['campaign-web/frontend/src/','campaign-web/frontend/design.md','campaign-web/docs/DESIGN_SYSTEM.md'],[],
     'Current Operations queue/workspace/manual inputs and retained older tools. Localization and actual user studies remain planned.'),
    ('inventory','Inventory and reservations',[],
     ['inventory','stock','sku_allocation','sku','reservation','api_main_plan','api_main_planresult','app_sellerdrawer','domain_operations_allocations','domain_operations_product','domain_operations_inbound','opseditors_orderqueue'],
     'Implemented shared per-SKU allocation, reservations, prepared quantities and dated inbound; actual inventory confirmation remains input.'),
    ('staffing','Workers, time and wages',[],
     ['staffing','capacity','wage','labor','minutes','api_main_plan','app_sellerdrawer','domain_operations_schedule','domain_operations_calendar','domain_operations_advance','domain_operations_team','size_estimate','teamplanner'],
     'Implemented size-based editable timing, multi-person work and shift/deadline scheduling. Real-world timing calibration remains planned.'),
    ('finance','Seller impact and platform scenarios',
     ['campaign-web/api/loss.py','campaign-web/frontend/src/LossAssessment.tsx'],
     ['seller_loss','financial','finance','commission','profit','simulate','simulator','impactbreakdown','plancomparison'],
     'Implemented nullable seller impact categories, separate platform commission and added-pay comparisons; real financial effects remain unproven.'),
    ('operations_plan','Olist Operations implementation and roadmap',
     [PLAN,'campaign-web/docs/OPERATIONS_IMPLEMENTATION.md','campaign-web/domain/operations.py','campaign-web/api/operations.py','campaign-web/frontend/src/OperationsApp.tsx','campaign-web/docs/planning/olist-operations-wireframe.svg'],[],
     'Implemented local Operations increment. Wireframe is illustrative design history; operator study, calibration, multiuser access and deployment remain PLANNED.'),
    ('quality','Verification and release evidence',
     ['campaign-web/tests/','campaign-web/frontend/e2e/','verify_campaign_notebook.py','verify_comments_workbook.py'],
     ['verification','release_gate','test_','validation'],
     'Existing source checks; planned acceptance cases are not claimed as executed tests.'),
    ('tooling','Graphify and project instructions',
     ['AGENTS.md','campaign-web/scripts/','campaign-web/Run.ps1',MODULE_MAP],[],
     'Internal development tools only. No website graph route and no external data/AI API.'),
]


def source_path(node):
    raw=str(node.get('source_file') or '').replace('\\','/')
    prefix=ROOT.as_posix().rstrip('/')+'/'
    if raw.casefold().startswith(prefix.casefold()):raw=raw[len(prefix):]
    return raw


def belongs(node, paths, terms):
    src=source_path(node)
    if any(src==p or (p.endswith('/') and src.startswith(p)) for p in paths):return True
    words=(str(node.get('id',''))+' '+str(node.get('label',''))).casefold()
    return any(term.casefold() in words for term in terms)


def export_sections():
    path=OUT/'graph.json'
    graph=json.loads(path.read_text(encoding='utf-8'))
    nodes={n['id']:n for n in graph['nodes']}
    edges=graph.get('links',graph.get('edges',[]))
    sections=OUT/'sections'
    sections.mkdir(exist_ok=True)
    generated=datetime.now(timezone.utc).isoformat()
    index=['# Internal Graphify sections','',
           'Generated from the central graph. These files are developer references, not website pages.',
           'No external API or remote AI is used. Verify source code before editing; PLANNED means a proposal.',
           '', '| Section | Focus nodes | Boundary nodes | Graph | Notes |',
           '| --- | ---: | ---: | --- | --- |']
    manifest=[]
    for key,title,paths,terms,status in SECTIONS:
        focus={nid for nid,n in nodes.items() if belongs(n,paths,terms)}
        relevant=[e for e in edges if e['source'] in focus or e['target'] in focus]
        selected=focus|{e[k] for e in relevant for k in ['source','target']}
        selected &= set(nodes)
        boundary=selected-focus
        rows=[]
        for nid in sorted(selected):
            row=dict(nodes[nid],section_scope='focus' if nid in focus else 'boundary')
            src=source_path(row)
            row['source_kind']=('plan_document' if src==PLAN or 'docs/planning/' in src
                                else 'source_code' if row.get('file_type')=='code'
                                else 'project_document' if src else 'external_reference')
            rows.append(row)
        links=[dict(e) for e in relevant if e['source'] in selected and e['target'] in selected]
        payload={'directed':graph.get('directed',False),'multigraph':graph.get('multigraph',False),
                 'graph':{'section_id':key,'label':title,'generated_at':generated,
                          'source_graph':'../graph.json','status':status,'boundary_nodes_included':True},
                 'nodes':rows,'links':links}
        (sections/f'{key}.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        file_counts=Counter(source_path(nodes[n]) for n in focus if source_path(nodes[n]))
        lines=[f'# {title}','',status,'',
               f'{len(focus)} focus nodes; {len(boundary)} boundary nodes; {len(links)} links.',
               'Boundary nodes show neighboring dependencies, not ownership by this section.',
               '', '## Source files','']
        for file,count in sorted(file_counts.items()):
            lines.append(f'- [{file}](../../{file}) ({count} focus nodes)')
        lines+=['','## Symbols and evidence locations','']
        for nid in sorted(focus):
            n=nodes[nid];src=source_path(n)
            lines.append(f'- `{nid}`: {n.get("label",nid)} — {src}:{n.get("source_location") or "unspecified"}')
        (sections/f'{key}.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
        index.append(f'| {key} | {len(focus)} | {len(boundary)} | [{title}](sections/{key}.json) | [Source index](sections/{key}.md) |')
        manifest.append({'section':key,'focus_nodes':len(focus),'boundary_nodes':len(boundary),
                         'links':len(links),'status':status})
    index+=['','## Current and planned behavior','',
            '[Feature boundaries](../campaign-web/docs/PROJECT_MODULE_MAP.md) and '
            '[latest Operations plan](../campaign-web/docs/OLIST_OPERATIONS_WORKSPACE_PLAN.md).',
            '', '## Query locally','', 'Run from campaign-web:', '', '```powershell',
            '.\\Run.ps1 graph query "LossAssessment calculate" --budget 1000',
            '.\\Run.ps1 graph query "staffing" --graph graphify-out/sections/staffing.json --budget 800',
            '```','', 'Section paths resolve from the workspace root. Use terms from graph labels; '
            'the CLI does not translate Thai questions automatically.', '',
            'Central extraction diagnostics remain in graph_health.json. These graphs are navigation '
            'aids and do not prove complete runtime dependency coverage.']
    (OUT/'SECTIONS.md').write_text('\n'.join(index)+'\n',encoding='utf-8')
    (OUT/'sections_manifest.json').write_text(json.dumps({'generated_at':generated,'sections':manifest},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'sections':len(manifest),'focus_counts':{r['section']:r['focus_nodes'] for r in manifest}}),flush=True)


if __name__=='__main__':export_sections()
