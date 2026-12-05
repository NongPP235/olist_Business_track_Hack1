"""Graphify structural extraction and audited semantic merge for this workspace.

First: Run.ps1 graph detect; then agent semantic extraction; finally Run.ps1 graph.
No API key or external model is required.
"""
from pathlib import Path
import json
import os
import sys
from graphify.detect import detect, save_manifest
from graphify.extract import extract
from graphify.cache import check_semantic_cache, save_semantic_cache
from graphify.build import build_from_json
from graphify.cluster import cluster, score_all
from graphify.analyze import god_nodes, surprising_connections, suggest_questions
from graphify.report import generate
from graphify.export import to_json
from graphify.exporters.html import to_html
from graphify.diagnostics import diagnose_extraction, format_diagnostic_report

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'graphify-out'
SPEC=Path.home()/'.codex/skills/graphify/references/extraction-spec.md'
EXCLUDES=['.analysis_deps','.notebook_deps','.web_deps','.venv','node_modules','dist','tmp','outputs',
          'artifacts','analysis_results','campaign_feasibility','campaign_notebook_output','olist_insights',
          'retention_painpoints','review_comments','shipping_wait','test-results','playwright-report',
          'public','.hallmark','local_data','olist-operations-wireframe.png','package-lock.json','requirements-lock.txt','__pycache__','.pytest_cache']


def write(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')


def detect_corpus():
    OUT.mkdir(exist_ok=True)
    (OUT/'.graphify_python').write_text(sys.executable,encoding='utf-8')
    (OUT/'.graphify_root').write_text(str(ROOT),encoding='utf-8')
    write('.graphify_build.json',{'excludes':EXCLUDES,'gitignore':True})
    found=detect(ROOT,extra_excludes=EXCLUDES,cache_root=ROOT)
    write('.graphify_detect.json',found)
    print(json.dumps({'files':found['total_files'],'words':found.get('total_words'),
                      'categories':{k:len(v) for k,v in found['files'].items()},
                      'skipped_sensitive':found.get('skipped_sensitive',[])}),flush=True)
    if found['total_files']>500 or found.get('total_words',0)>2_000_000:
        raise SystemExit('Corpus exceeds skill limit; ask user to narrow before extraction.')
    docs=[p for k in ['document','paper','image'] for p in found['files'].get(k,[])]
    nodes,edges,hyper,uncached=check_semantic_cache(docs,root=ROOT,prompt_file=SPEC)
    write('.graphify_cached.json',{'nodes':nodes,'edges':edges,'hyperedges':hyper})
    (OUT/'.graphify_uncached.txt').write_text('\n'.join(uncached),encoding='utf-8')
    # Previous chunks must not be merged into an incremental extraction again.
    for stale in OUT.glob('.graphify_chunk_*.json'):
        stale.unlink()
    print('Semantic files to extract:',json.dumps(uncached,ensure_ascii=False),flush=True)


def ast_extract():
    found=json.loads((OUT/'.graphify_detect.json').read_text(encoding='utf-8'))
    files=[Path(p) for p in found['files']['code']]
    ast=extract(files,cache_root=ROOT,root=ROOT,parallel=False)
    write('.graphify_ast.json',ast)
    print(f"AST: {len(ast['nodes'])} nodes, {len(ast['edges'])} edges",flush=True)


def build():
    os.chdir(ROOT)
    detection=json.loads((OUT/'.graphify_detect.json').read_text(encoding='utf-8'))
    ast=json.loads((OUT/'.graphify_ast.json').read_text(encoding='utf-8'))
    cached=json.loads((OUT/'.graphify_cached.json').read_text(encoding='utf-8'))
    semantic={'nodes':cached['nodes'],'edges':cached['edges'],'hyperedges':cached['hyperedges']}
    fresh={'nodes':[],'edges':[],'hyperedges':[]}
    coverage={}
    for path in sorted(OUT.glob('.graphify_chunk_*.json')):
        chunk=json.loads(path.read_text(encoding='utf-8'))
        coverage.update(chunk.get('coverage',{}))
        for key in fresh:fresh[key].extend(chunk.get(key,[]))
    docs=[p for k in ['document','paper','image'] for p in detection['files'].get(k,[])]
    uncached=(OUT/'.graphify_uncached.txt').read_text(encoding='utf-8').splitlines()
    for path in uncached:
        total=len(Path(path).read_text(encoding='utf-8').splitlines())
        if coverage.get(path,0)<total:raise ValueError(f'Incomplete semantic coverage: {path}')
    save_semantic_cache(fresh['nodes'],fresh['edges'],fresh['hyperedges'],root=ROOT,
                        allowed_source_files=uncached,prompt_file=SPEC)
    for key in semantic:semantic[key].extend(fresh[key])
    for row in semantic['nodes']+semantic['edges']:row.setdefault('_origin','semantic')
    write('.graphify_semantic.json',semantic)
    seen={r['id'] for r in ast['nodes']}
    merged={'nodes':list(ast['nodes']),'edges':ast['edges']+semantic['edges'],
            'hyperedges':semantic['hyperedges'],'input_tokens':0,'output_tokens':0}
    for row in semantic['nodes']:
        if row['id'] not in seen:merged['nodes'].append(row);seen.add(row['id'])
    write('.graphify_extract.json',merged)
    graph=build_from_json(merged,root=str(ROOT),directed=False)
    if not graph:raise ValueError('Empty extraction')
    communities=cluster(graph);cohesion=score_all(graph,communities)
    gods=god_nodes(graph);surprises=surprising_connections(graph,communities)
    # Label from source evidence rather than assigning opaque community numbers.
    labels={}
    for cid,ids in communities.items():
        paths=' '.join(str(graph.nodes[n].get('source_file','')) for n in ids)
        labels[cid]=('Frontend workspace' if 'frontend' in paths else 'API and planning' if 'campaign-web/api' in paths or 'campaign-web\\api' in paths else 'Model training and evaluation' if 'campaign-web/ml' in paths or 'campaign-web\\ml' in paths else 'Olist analysis and data')
    questions=suggest_questions(graph,communities,labels)
    if not to_json(graph,communities,str(OUT/'graph.json'),community_labels=labels):raise ValueError('Graph shrink guard refused write')
    report=generate(graph,communities,cohesion,labels,gods,surprises,detection,{'input':0,'output':0},str(ROOT),suggested_questions=questions)
    report=report.replace('- Token cost: 0 input · 0 output','- Token cost: AST = 0; host semantic token usage unavailable (not measured).')
    report+='\n\n## Token accounting\nAST uses no LLM tokens. Semantic extraction used the host agent; token usage is not exposed by this host. Zero JSON fields are placeholders, not a measured zero cost.\n'
    (OUT/'GRAPH_REPORT.md').write_text(report,encoding='utf-8')
    write('.graphify_analysis.json',{'communities':communities,'cohesion':cohesion,'gods':gods,'surprises':surprises,'questions':questions})
    write('.graphify_labels.json',labels)
    diagnostic=diagnose_extraction(merged,directed=False,root=str(ROOT))
    write('graph_health.json',diagnostic)
    with (OUT/'GRAPH_REPORT.md').open('a',encoding='utf-8') as stream:
        stream.write('\n## Graph integrity limitations\nRaw extraction diagnostics: '+str(diagnostic.get('dangling_endpoint_edges',0))+' dangling-endpoint references (largely imports outside this corpus), '+str(diagnostic.get('self_loop_edges',0))+' self-loop, '+str(diagnostic.get('undirected_same_endpoint_collapsed_edges',0))+' same-endpoint relation collapses. The graph builder resolves external placeholders; this is not evidence that every referenced symbol has a source definition in this corpus. Some scanned configuration/entry/test files yielded no AST symbols; see AST extraction diagnostics for the exact list. Treat this graph as a navigation aid, not complete dependency verification. See graph_health.json for the raw diagnostics.\n')
    print(format_diagnostic_report(diagnostic),flush=True)
    if graph.number_of_nodes()>5000:print('WARNING: more than 5000 nodes; HTML will aggregate communities.',flush=True)
    to_html(graph,communities,str(OUT/'graph.html'),community_labels=labels)
    # Graphify's default HTML uses a CDN. Make generated graphs work offline.
    import re
    import shutil
    vendor=ROOT/'campaign-web/frontend/node_modules/vis-network/standalone/umd/vis-network.min.js'
    if not vendor.exists():raise FileNotFoundError('Run npm ci in frontend to provide the local graph renderer.')
    (OUT/'vendor').mkdir(exist_ok=True)
    shutil.copyfile(vendor,OUT/'vendor/vis-network.min.js')
    html_path=OUT/'graph.html'
    html_path.write_text(re.sub(r'<script src="https://unpkg\.com/vis-network[^\"]*"[\s\S]*?</script>', '<script src="./vendor/vis-network.min.js"></script>',html_path.read_text(encoding='utf-8')),encoding='utf-8')
    save_manifest(detection['files'],str(OUT/'manifest.json'),root=ROOT)
    from scripts.graph_sections import export_sections
    export_sections()
    print(json.dumps({'nodes':graph.number_of_nodes(),'edges':graph.number_of_edges(),'communities':len(communities),'semantic_files':len(docs)}),flush=True)


def query_graph():
    # This installed Graphify command traverses the local graph; no remote model.
    os.chdir(ROOT)
    args=sys.argv[3:] or ['--help']
    sys.argv=['graphify','query',*args]
    from graphify.__main__ import main
    main()


def export_sections():
    from scripts.graph_sections import export_sections as export
    export()


if __name__=='__main__':
    phase=sys.argv[2] if len(sys.argv)>2 else 'build'
    {'detect':detect_corpus,'ast':ast_extract,'build':build,'query':query_graph,'sections':export_sections}[phase]()
