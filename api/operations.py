"""Olist Operations API with shared PostgreSQL or local SQLite persistence."""
from pathlib import Path
from datetime import datetime,timezone
import uuid
from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import Field
from domain.operations import Scenario,Contract,evaluate,WAGES,VERSION
from domain.assumptions import PRESETS,make_assumed_scenario
from domain.queue_readiness import PROJECTION_VERSION,projection_signature as file_projection_signature,deadline_summary
from .repository import repository
from . import evidence_store

ROOT=Path(__file__).resolve().parents[1]
router=APIRouter(prefix='/api/operations',tags=['Olist Operations'])


def projection_signature(root):
    return evidence_store.projection_signature(root,file_projection_signature)


@evidence_store.evidence_cache
def data():
    return evidence_store.load_json('operations_data.json')


@router.get('/queue')
def queue(q:str='',state:str='',status:str='all',offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100),
          preset:Literal['trend','tight','ready']='trend',deadline_scope:Literal['all','not_overdue','overdue']='all'):
    d=data();rows=d['queue']
    projections=queue_projections();metadata=queue_deadlines()
    selected=next(p for p in PRESETS if p['key']==preset)
    with repository() as repo:stored=repo.cases(seller_only=True)
    latest={}
    for record in stored:
        if record['seller_id'] in latest:continue
        result=record['result']
        latest[record['seller_id']]={'id':record['id'],'title':record['title'],'created_at':record['created_at'],'complete':result['complete'],
                                      'base_late_orders':result['summary']['base_late_orders'],'shortage_units':result['summary']['shortage_units'],'orders':result['summary']['orders']}
    rows=[dict(r,**metadata[r['seller_id']],has_saved_plan=r['seller_id'] in latest,latest_plan=latest.get(r['seller_id']),
               plan=projections.get(r['seller_id'],{}).get(preset))
          for r in rows if (not q or q.casefold() in (r['city']+' '+r['seller_id']).casefold()) and (not state or state==r['state'])]
    if status=='saved':rows=[r for r in rows if r['has_saved_plan']]
    if status=='missing':rows=[r for r in rows if not r['plan'] or not r['plan']['complete']]
    if status=='overdue':deadline_scope='overdue'  # compatibility for earlier local clients
    counts={'all':len(rows),'not_overdue':sum(not r['overdue_orders'] for r in rows),'overdue':sum(bool(r['overdue_orders']) for r in rows)}
    if deadline_scope!='all':rows=[r for r in rows if r['deadline_status']==deadline_scope]
    rows.sort(key=lambda r:(r['nearest_deadline'] or '9999',-((r['plan'] or {}).get('upcoming_base_late_orders') or 0),r['seller_id']))
    return {'as_of':d['as_of'],'summary':d['summary'],'states':sorted({r['state'] for r in d['queue']}),
            'total':len(rows),'items':rows[offset:offset+limit],'limitations':d['limitations'],
            'assumptions_available':assumption_data() is not None,'deadline_counts':counts,'deadline_scope':deadline_scope,
            'preset':selected,'projection_available':bool(projections)}


@evidence_store.evidence_cache
def queue_deadlines():
    d=data()
    return {r['seller_id']:deadline_summary(Scenario.model_validate(d['profiles'][r['seller_id']]['scenario']),d['as_of']) for r in d['queue']}


@evidence_store.evidence_cache
def queue_projections():
    try:
        report=evidence_store.load_json('operations_scenario_results.json',optional=True)
        if report is None:return {}
        if report.get('queue_projection_version')!=PROJECTION_VERSION:return {}
        if report.get('history_cutoff')!=data()['as_of']:return {}
        if report.get('queue_projection_signature')!=projection_signature(ROOT):return {}
        return report['seller_results']
    except (FileNotFoundError,ValueError,KeyError):return {}


@router.get('/sellers/{seller_id}')
def workspace(seller_id:str):
    p=data()['profiles'].get(seller_id)
    if not p:raise HTTPException(404,'ไม่พบร้านนี้ใน Dataset')
    raw=Scenario.model_validate(p['scenario'])
    evidence=assumption_data()
    options=[{**preset,'scenario':make_assumed_scenario(raw,preset['key'],evidence).model_dump(mode='json')} for preset in PRESETS] if evidence else []
    return {**p,'scenario':raw.model_dump(mode='json'),'assumption_options':options,'default_assumption':'trend',
            'wage_references':WAGES,'source_note':'ออเดอร์อนุมัติแล้วและยังไม่มีเวลาส่งมอบก่อน snapshot; สต็อก/เวลา/ทีมเป็น input หรือสมมติฐาน'}


@evidence_store.evidence_cache
def assumption_data():
    return evidence_store.load_json('operations_assumptions.json',optional=True)


@router.get('/dataset')
def dataset_info():
    return evidence_store.info()


@router.post('/evaluate')
def assess(scenario:Scenario):
    return evaluate(scenario)


@router.get('/example')
def example():
    def p(k,name,price,n,time,stock,other):
        return {'product_id':k,'name':name,'price':price,'size_group':n,'minutes_low':time,'minutes_mode':time,'minutes_high':time,'time_source':'user','on_hand':stock,'reserved_other':other,'reserved_for_plan':0,'stock_source':'assumed'}
    payload={'title':'ตัวอย่างสมมติ · สต็อกและคนไม่พร้อม','source':'illustrative','start_at':'2017-11-24T09:00','timezone':'America/Sao_Paulo',
            'products':[p('S','สินค้าขนาดเล็ก',20,'small',3,8,2),p('M','สินค้าขนาดกลาง',50,'medium',6,6,1),p('L','สินค้าขนาดใหญ่',200,'large',12,2,1)],
            'orders':[{'order_id':'B-002','deadline':'2017-11-24T09:15','lines':[{'product_id':'M','quantity':4}]},
                      {'order_id':'C-003','deadline':'2017-11-24T09:30','lines':[{'product_id':'L','quantity':2}]},
                      {'order_id':'A-001','deadline':'2017-11-24T10:20','lines':[{'product_id':'S','quantity':6}]}],
            'team':{'workers':2,'hours_per_day':2,'days':1,'utilization':.75,'wage_per_hour':4.26,'overhead_minutes':2,'source':'estimated'},
            'finance':{'lost_sales_pct':20,'margin_pct':25,'handling_per_late':5,'expedite_per_late':8,'penalty_per_late':0,'refund_fee_per_lost':0,'extra_labor_minutes_per_late':0}}

    return Scenario.model_validate(payload).model_dump(mode='json')


class Save(Contract):
    scenario:Scenario


@router.post('/cases')
def save_case(body:Save):
    s=body.scenario;result=evaluate(s);id=uuid.uuid4().hex;now=datetime.now(timezone.utc).isoformat()
    with repository() as repo:
        repo.insert_case({'id':id,'title':s.title,'seller_id':s.seller_id,'created_at':now,'version':VERSION,
                          'payload':s.model_dump(mode='json'),'result':result})
    return {'id':id,'title':s.title,'created_at':now,'version':VERSION}


@router.get('/cases')
def list_cases():
    with repository() as repo:rows=repo.cases()
    return {'items':[dict(id=r['id'],title=r['title'],seller_id=r['seller_id'],created_at=r['created_at'],version=r['version'],summary=r['result']['summary']) for r in rows]}


@router.get('/cases/{case_id}')
def get_case(case_id:str):
    with repository() as repo:r=repo.case(case_id)
    if not r:raise HTTPException(404,'ไม่พบแผนที่บันทึก')
    return {'id':r['id'],'created_at':r['created_at'],'scenario':r['payload'],'result':r['result']}


class Observation(Contract):
    order_id:str=Field(min_length=1,max_length=100)
    prep_minutes:float|None=Field(None,ge=0,le=100000)
    handoff_at:datetime|None=None
    note:str=Field('',max_length=1000)


@router.post('/cases/{case_id}/observations')
def record_observation(case_id:str,body:Observation):
    case=get_case(case_id)
    if body.order_id not in {o['order_id'] for o in case['scenario']['orders']}:raise HTTPException(422,'ออเดอร์นี้ไม่ได้อยู่ในแผนที่บันทึก')
    id=uuid.uuid4().hex;now=datetime.now(timezone.utc).isoformat()
    with repository() as repo:
        repo.insert_observation({'id':id,'case_id':case_id,'order_id':body.order_id,'recorded_at':now,
                                 'prep_minutes':body.prep_minutes,'handoff_at':body.handoff_at.isoformat() if body.handoff_at else None,'note':body.note})
    return {'id':id,'recorded_at':now}


@router.get('/cases/{case_id}/observations')
def observations(case_id:str):
    get_case(case_id)
    with repository() as repo:rows=repo.observations(case_id)
    return {'items':rows}
