"""Local operational planning. Scenario fractions are not calibrated ML probabilities."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from typing import Literal
import math
import random
from pydantic import BaseModel, ConfigDict, Field, model_validator

VERSION='operations-1.1'
WAGES={2017:{'hourly':4.26,'monthly':937,'source':'https://www2.camara.leg.br/legin/fed/decret/2016/decreto-8948-29-dezembro-2016-784160-publicacaooriginal-151778-pe.html'},
       2018:{'hourly':4.34,'monthly':954,'source':'https://www2.camara.leg.br/legin/fed/decret/2017/decreto-9255-29-dezembro-2017-786044-publicacaooriginal-154677-pe.html'}}


class Contract(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)


def size_estimate(weight,volume):
    if not weight or not volume or weight<=0 or volume<=0:return {'size_group':'unknown','minutes_low':3,'minutes_mode':6,'minutes_high':10}
    if weight<=700 and volume<=6840:return {'size_group':'small','minutes_low':2,'minutes_mode':3,'minutes_high':4}
    if weight>6300 or volume>41244:return {'size_group':'large','minutes_low':8,'minutes_mode':12,'minutes_high':20}
    return {'size_group':'medium','minutes_low':4,'minutes_mode':6,'minutes_high':8}


class Inbound(Contract):
    quantity:int=Field(ge=0,le=50000)
    available_at:datetime|None=None


class Product(Contract):
    product_id:str=Field(min_length=1,max_length=100)
    name:str=Field(min_length=1,max_length=200)
    price:float=Field(ge=0,le=1e7)
    variable_cost:float|None=Field(None,ge=0,le=1e7)
    weight_g:float|None=Field(None,ge=0)
    volume_cm3:float|None=Field(None,ge=0)
    size_group:str='unknown'
    minutes_low:float=Field(2,gt=0,le=480)
    minutes_mode:float=Field(3,gt=0,le=480)
    minutes_high:float=Field(4,gt=0,le=480)
    people_per_unit:int=Field(1,ge=1,le=4)
    on_hand:int|None=Field(None,ge=0,le=50000)
    reserved_other:int|None=Field(None,ge=0,le=50000)
    reserved_for_plan:int|None=Field(None,ge=0,le=50000)
    inbound:list[Inbound]=Field(default_factory=list,max_length=20)
    time_source:Literal['estimated','user']='estimated'
    stock_source:Literal['unknown','assumed','confirmed']='unknown'

    @model_validator(mode='after')
    def ordered_range(self):
        if not self.minutes_low<=self.minutes_mode<=self.minutes_high:raise ValueError('เวลาแพ็กต้องเรียง ต่ำ ≤ ค่ากลาง ≤ สูง')
        return self


class Line(Contract):
    product_id:str
    quantity:int=Field(ge=1,le=5000)
    prepared:int=Field(0,ge=0)
    unit_price:float|None=Field(None,ge=0,le=1e7)

    @model_validator(mode='after')
    def remaining_valid(self):
        if self.prepared>self.quantity:raise ValueError('จำนวนที่เตรียมแล้วเกินจำนวนสั่ง')
        return self


class Order(Contract):
    order_id:str=Field(min_length=1,max_length=100)
    destination_state:str|None=Field(None,pattern=r'^[A-Z]{2}$')
    deadline:datetime
    ready_at:datetime|None=None
    status:Literal['pending','ready','shipped']='pending'
    lines:list[Line]=Field(min_length=1,max_length=100)


class Shift(Contract):
    start:datetime
    end:datetime


class Team(Contract):
    workers:int|None=Field(1,ge=0,le=50)
    hours_per_day:float=Field(6,gt=0,le=16)
    days:int=Field(4,ge=1,le=30)
    utilization:float=Field(.75,gt=0,le=1)
    wage_per_hour:float|None=Field(4.26,ge=0,le=10000)
    employer_addon_pct:float|None=Field(None,ge=0,le=300)
    overhead_minutes:float=Field(2,ge=0,le=60)
    source:Literal['estimated','user']='estimated'
    shifts:list[Shift]=Field(default_factory=list,max_length=60)


class Finance(Contract):
    lost_sales_pct:float|None=Field(None,ge=0,le=100)
    margin_pct:float|None=Field(None,ge=0,le=100)
    handling_per_late:float|None=Field(None,ge=0,le=1e6)
    expedite_per_late:float|None=Field(None,ge=0,le=1e6)
    penalty_per_late:float|None=Field(None,ge=0,le=1e6)
    refund_fee_per_lost:float|None=Field(None,ge=0,le=1e6)
    extra_labor_minutes_per_late:float|None=Field(None,ge=0,le=480)
    commission_pct:float|None=Field(None,ge=0,le=100)


class Assumptions(Contract):
    version:str='assumptions-1'
    key:str
    label:str
    description:str
    history_cutoff:str
    lookback_days:int=28
    horizon_days:int=4
    reservation_note:str
    finance_note:str
    overdue_orders:int=0
    user_modified:bool=False
    product_basis:dict[str,dict[str,float|int|str|None]]=Field(default_factory=dict)


class Scenario(Contract):
    title:str=Field('แผนทดลอง',min_length=1,max_length=160)
    seller_id:str|None=None
    source:Literal['dataset_replay','manual','illustrative']='manual'
    source_as_of:str|None=None
    start_at:datetime
    timezone:str='America/Sao_Paulo'
    mode:Literal['detailed','aggregate']='detailed'
    products:list[Product]=Field(max_length=200)
    orders:list[Order]=Field(default_factory=list,max_length=1000)
    aggregate_quantities:dict[str,int]=Field(default_factory=dict)
    aggregate_order_count:int=Field(0,ge=0,le=1000)
    common_deadline:datetime|None=None
    team:Team=Field(default_factory=Team)
    finance:Finance=Field(default_factory=Finance)
    assumptions:Assumptions|None=None
    seed:int=Field(42,ge=0,le=2**31-1)
    simulations:int=Field(200,ge=50,le=1000)

    @model_validator(mode='after')
    def coherent(self):
        try:ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError:raise ValueError('ไม่รู้จักเขตเวลานี้')
        ids=[p.product_id for p in self.products]
        if len(ids)!=len(set(ids)):raise ValueError('รหัสสินค้าซ้ำ')
        if len({o.order_id for o in self.orders})!=len(self.orders):raise ValueError('รหัสออเดอร์ซ้ำในแผนร้านนี้')
        if self.mode=='detailed':
            if self.aggregate_quantities or self.aggregate_order_count:raise ValueError('แบบละเอียดนับออเดอร์จากรายการจริง ไม่รับยอดรวมซ้ำ')
            if any(l.product_id not in ids for o in self.orders for l in o.lines):raise ValueError('มีออเดอร์อ้างอิงสินค้าที่ไม่มีในรายการ')
            count=sum(l.quantity for o in self.orders for l in o.lines)
        else:
            if self.orders:raise ValueError('แบบรวมไม่รับรายการออเดอร์แยก')
            if self.common_deadline is None:raise ValueError('แบบรวมต้องระบุกำหนดส่งร่วม')
            if any(k not in ids or type(v) is not int or v<0 for k,v in self.aggregate_quantities.items()):raise ValueError('จำนวนสินค้ารวมต้องเป็นจำนวนเต็มไม่ติดลบ และอ้างอิงสินค้าที่มี')
            count=sum(self.aggregate_quantities.values())
            if self.aggregate_order_count>count:raise ValueError('จำนวนออเดอร์เกินจำนวนชิ้น กรุณาตรวจรายการ')
        if count>20000:raise ValueError('แผนทดลองรองรับไม่เกิน 20,000 ชิ้นต่อครั้ง')
        shifts=calendar(self)
        if any(a>=b for a,b in shifts):raise ValueError('เวลาสิ้นสุดกะต้องหลังเวลาเริ่ม')
        if any(shifts[i][1]>shifts[i+1][0] for i in range(len(shifts)-1)):raise ValueError('กะทำงานซ้อนกัน')
        return self


def epoch(value,s):
    dt=value if value.tzinfo else value.replace(tzinfo=ZoneInfo(s.timezone))
    return dt.timestamp()


def calendar(s):
    if s.team.shifts:return sorted((epoch(x.start,s),epoch(x.end,s)) for x in s.team.shifts)
    start=s.start_at if s.start_at.tzinfo else s.start_at.replace(tzinfo=ZoneInfo(s.timezone))
    return [(epoch(start+timedelta(days=d),s),epoch(start+timedelta(days=d),s)+s.team.hours_per_day*3600) for d in range(s.team.days)]


def local_time(ts,s):
    return datetime.fromtimestamp(ts,ZoneInfo(s.timezone)).isoformat() if ts is not None and math.isfinite(ts) else None


def advance(start,minutes,shifts,efficiency):
    if minutes==0:return start
    left=minutes*60
    for a,b in shifts:
        at=max(start,a)
        if at>=b:continue
        capacity=(b-at)*efficiency
        if left<=capacity+1e-7:return at+left/efficiency
        left-=capacity;start=b
    return None


def allocations(s,orders,products):
    start=epoch(s.start_at,s)
    batches={};unknown=set(); totals={p.product_id:{'required':0,'allocated':0,'shortage':0,'unknown':p.on_hand is None or p.reserved_other is None} for p in s.products}
    for p in s.products:
        if p.on_hand is None or p.reserved_other is None:unknown.add(p.product_id)
        batches[p.product_id]=[[start,max(0,(p.on_hand or 0)-(p.reserved_other or 0))]]
        batches[p.product_id]+=[[epoch(x.available_at,s),x.quantity] for x in p.inbound if x.available_at is not None]
        batches[p.product_id].sort()
    result={}
    for o in orders:
        row={'allocations':[],'stock_unknown':False,'shortage':0,'release':max(start,epoch(o.ready_at,s) if o.ready_at else start)}
        cutoff=max(start,epoch(o.deadline,s))
        for l in o.lines:
            needed=max(0,l.quantity-l.prepared) if o.status!='ready' else 0
            totals[l.product_id]['required']+=needed
            uncertain=l.product_id in unknown and needed>0
            left=needed;given=0;release=row['release']
            if not uncertain:
                for b in batches[l.product_id]:
                    if b[0]>cutoff:continue
                    take=min(left,b[1]);b[1]-=take;left-=take;given+=take
                    if take:release=max(release,b[0])
            row['stock_unknown']|=uncertain
            if not uncertain:row['shortage']+=left
            row['release']=release
            totals[l.product_id]['allocated']+=given
            if not uncertain:totals[l.product_id]['shortage']+=left
            row['allocations'].append({'product_id':l.product_id,'quantity':l.quantity,'prepared':l.prepared,'required':needed,'allocated':None if uncertain else given,'shortage':None if uncertain else left})
        result[o.order_id]=row
    return result,totals


def schedule(s,orders,alloc,products,times,workers,ignore_stock=False):
    shifts=calendar(s);start=epoch(s.start_at,s)
    free=[start]*workers;results={}
    for o in orders:
        a=alloc[o.order_id];deadline=epoch(o.deadline,s)
        if a['shortage'] and not ignore_stock:
            results[o.order_id]={'finish':None,'late':True,'reason':'stock'};continue
        finish=max(start,epoch(o.ready_at,s) if o.ready_at else start,a['release'])
        failed=False;has_work=False
        for l in o.lines:
            p=products[l.product_id];count=max(0,l.quantity-l.prepared) if o.status!='ready' else 0
            for _ in range(count):
                has_work=True;k=p.people_per_unit
                if workers<k:failed=True;break
                chosen=sorted(range(workers),key=lambda i:free[i])[:k]
                task_start=max(a['release'],max(free[i] for i in chosen))
                done=advance(task_start,times[l.product_id],shifts,s.team.utilization)
                for i in chosen:free[i]=done if done is not None else math.inf
                if done is None:failed=True;break
                finish=max(finish,done)
            if failed:break
        if not failed and o.status!='ready' and s.team.overhead_minutes>0:
            has_work=True
            unit_finish=finish
            labels=s.aggregate_order_count if s.mode=='aggregate' else 1
            for _ in range(labels):
                if not workers:failed=True;break
                i=min(range(workers),key=lambda n:free[n])
                done=advance(max(unit_finish,free[i]),s.team.overhead_minutes,shifts,s.team.utilization)
                free[i]=done if done is not None else math.inf
                if done is None:failed=True;break
                finish=max(finish,done)
        if not has_work:finish=max(start,a['release'])
        late=failed or finish>deadline+1e-6
        results[o.order_id]={'finish':None if failed else finish,'late':late,'reason':'no_staff' if failed and not workers else 'shift_capacity' if failed else 'past_deadline' if deadline<start else 'time' if late else 'ready'}
    return results


def financials(s,orders,products,probabilities,complete):
    f=s.finance
    expected=sum(probabilities.values()) if complete else None
    exposure=sum(probabilities[o.order_id]*sum(l.quantity*(l.unit_price if l.unit_price is not None else products[l.product_id].price) for l in o.lines) for o in orders) if complete else None
    lost_orders=expected*f.lost_sales_pct/100 if expected is not None and f.lost_sales_pct is not None else None
    sales=exposure*f.lost_sales_pct/100 if exposure is not None and f.lost_sales_pct is not None else None
    contribution=None
    if sales is not None and f.margin_pct is not None:contribution=sales*f.margin_pct/100
    elif sales is not None and all(products[l.product_id].variable_cost is not None for o in orders for l in o.lines):
        if all(products[l.product_id].variable_cost<=(l.unit_price if l.unit_price is not None else products[l.product_id].price) for o in orders for l in o.lines):
            contribution=sum(probabilities[o.order_id]*f.lost_sales_pct/100*sum(l.quantity*((l.unit_price if l.unit_price is not None else products[l.product_id].price)-products[l.product_id].variable_cost) for l in o.lines) for o in orders)
    def per_late(v):return expected*v if expected is not None and v is not None else None
    handling=per_late(f.handling_per_late);expedite=per_late(f.expedite_per_late);penalty=per_late(f.penalty_per_late)
    refund=lost_orders*f.refund_fee_per_lost if lost_orders is not None and f.refund_fee_per_lost is not None else None
    labor=per_late(f.extra_labor_minutes_per_late)
    labor=labor/60/s.team.utilization*s.team.wage_per_hour if labor is not None and s.team.wage_per_hour is not None else None
    if labor is not None and s.team.employer_addon_pct is not None:labor*=1+s.team.employer_addon_pct/100
    parts=[contribution,handling,expedite,penalty,refund,labor]
    return {'merchandise_exposure_brl':exposure,'lost_orders':lost_orders,'lost_sales_brl':sales,'lost_contribution_brl':contribution,
            'handling_brl':handling,'expedite_brl':expedite,'penalty_brl':penalty,'refund_fees_brl':refund,'extra_labor_brl':labor,
            'seller_loss_brl':sum(parts) if all(x is not None for x in parts) else None,
            'known_components_brl':sum(x for x in parts if x is not None),
            'platform_commission_brl':sales*f.commission_pct/100 if sales is not None and f.commission_pct is not None else None,
            'scope':'assumed late handoff, not late customer arrival; contribution after variable costs; original shift wages excluded from loss; extra costs exclude amounts already in margin'}


def evaluate(s:Scenario):
    aggregate=s.mode=='aggregate'
    if aggregate:
        lines=[Line(product_id=k,quantity=v) for k,v in s.aggregate_quantities.items() if v]
        orders=[Order(order_id='aggregate_workload',deadline=s.common_deadline,lines=lines)] if lines else []
    else:orders=[o for o in s.orders if o.status!='shipped']
    orders=sorted(orders,key=lambda o:(epoch(o.deadline,s),o.order_id))
    products={p.product_id:p for p in s.products}
    alloc,totals=allocations(s,orders,products)
    missing=[]
    for p in s.products:
        if not totals[p.product_id]['required']:continue
        if p.on_hand is None:missing.append(f'สต็อก: {p.name}')
        if p.reserved_other is None:missing.append(f'ยอดจองให้งานอื่น: {p.name}')
    if s.team.workers is None:missing.append('จำนวนคน')
    complete=not missing
    # Bound simulation effort for large manual workloads; report actual rounds.
    task_count=sum(max(0,l.quantity-l.prepared) for o in orders for l in o.lines)+(s.aggregate_order_count if aggregate else len(orders))
    rounds=min(s.simulations,max(50,500000//max(1,task_count)))
    times={p.product_id:p.minutes_mode for p in s.products}
    base=schedule(s,orders,alloc,products,times,s.team.workers or 0)
    counts={o.order_id:0 for o in orders}
    # Shared SKU-level uncertainty per run preserves systematic timing uncertainty.
    if complete:
        rng=random.Random(s.seed)
        for _ in range(rounds):
            draws={p.product_id:rng.triangular(p.minutes_low,p.minutes_high,p.minutes_mode) for p in s.products}
            run=schedule(s,orders,alloc,products,draws,s.team.workers or 0)
            for k in counts:counts[k]+=int(run[k]['late'])
    probabilities={k:v/rounds for k,v in counts.items()} if complete else {}
    work=sum(max(0,l.quantity-l.prepared)*times[l.product_id]*products[l.product_id].people_per_unit for o in orders if o.status!='ready' for l in o.lines)
    overhead=(s.aggregate_order_count if aggregate else sum(o.status!='ready' for o in orders))*s.team.overhead_minutes
    work+=overhead
    needed=0 if not orders else None
    future=[o for o in orders if epoch(o.deadline,s)>epoch(s.start_at,s)]
    if future:
        for n in range(1,51):
            candidate=schedule(s,orders,alloc,products,times,n,ignore_stock=True)
            if not any(candidate[o.order_id]['late'] for o in future):needed=n;break
    elif orders:needed=None
    shifts=calendar(s);paid_hours=sum((b-a)/3600 for a,b in shifts)
    wage=s.team.wage_per_hour
    paid=paid_hours*s.team.workers*wage if s.team.workers is not None and wage is not None else None
    extra=max(0,needed-s.team.workers) if needed is not None and s.team.workers is not None else None
    required_units=sum(t['required'] for t in totals.values())
    rows=[]
    for o in orders:
        a=alloc[o.order_id];r=base[o.order_id]
        rows.append({'order_id':o.order_id,'deadline':o.deadline.isoformat(),'required_units':sum(l['required'] for l in a['allocations']),
                     'stock_unknown':a['stock_unknown'],'shortage_units':a['shortage'] if not a['stock_unknown'] else None,'allocations':a['allocations'],
                     'person_minutes':sum(max(0,l.quantity-l.prepared)*times[l.product_id]*products[l.product_id].people_per_unit for l in o.lines)+(s.team.overhead_minutes*(s.aggregate_order_count if aggregate else 1) if o.status!='ready' else 0),
                     'finish_at':local_time(r['finish'],s),'base_late':r['late'] if complete else None,'conditional_time_late':r['late'],
                     'risk_fraction':probabilities.get(o.order_id),'reason':'missing_inputs' if not complete else r['reason'],
                     'merchandise_brl':sum(l.quantity*(l.unit_price if l.unit_price is not None else products[l.product_id].price) for l in o.lines)})
    finance=financials(s,orders,products,probabilities,complete and not aggregate)
    reference=WAGES.get(s.start_at.year)
    warnings=['เวลาต่อชิ้นและทีมเริ่มต้นเป็นสมมติฐาน ไม่ใช่การจับเวลาหรือจำนวนคนจริง','ความเสี่ยงนี้เป็นผลจำลองส่งมอบให้ขนส่ง ไม่ใช่โอกาสถึงลูกค้าช้าที่สอบเทียบแล้ว',
              'เริ่มแพ็กออเดอร์เมื่อของครบทั้งงาน; ชิ้นหนึ่งใช้จำนวนคนตามที่กำหนด; จัดคิวกำหนดส่งก่อน และให้งานต่อเนื่องข้ามกะได้',
              'คำนวณค่าจ้างตามกะ ไม่ลดค่าจ้างตามประสิทธิภาพ; ไม่รวมต้นทุนจ้างอื่นที่ยังไม่กรอก']
    if any(x.available_at is None and x.quantity>0 for p in s.products for x in p.inbound):warnings.append('ไม่นับของเข้าที่ไม่ทราบวันพร้อม')
    if aggregate:warnings.append('แบบรวมไม่ทราบสินค้าในแต่ละออเดอร์ จึงไม่ประเมินความเสี่ยงหรือกำไรระดับออเดอร์')
    if rounds<s.simulations:warnings.append(f'แผนขนาดใหญ่ใช้ {rounds} รอบจำลอง ผลสัดส่วนอาจหยาบกว่าแผนขนาดเล็ก')
    if s.assumptions:
        warnings.append('สต็อก ยอดจอง คน และการเงินเป็นสถานการณ์สมมติอิงข้อมูลก่อนวันตัด ไม่ใช่ยอดจริงของร้าน')
        if s.assumptions.overdue_orders:warnings.append(f'มี {s.assumptions.overdue_orders} งานเลยกำหนดก่อนเริ่มแผน การเติมสต็อกหรือเพิ่มคนไม่ย้อนกำหนดส่งเดิม')
    return {'version':VERSION,'risk_type':'capacity_scenario','calibrated':False,'event_type':'late_handoff','complete':complete,'missing_inputs':missing,
            'summary':{'orders':s.aggregate_order_count if aggregate else len(orders),'units':required_units,'person_minutes':work,
                       'shortage_units':sum(t['shortage'] for t in totals.values()) if not any(t['unknown'] and t['required'] for t in totals.values()) else None,
                       'base_late_orders':sum(r['late'] for r in base.values()) if complete and not aggregate else None,
                       'expected_late_orders':sum(probabilities.values()) if complete and not aggregate else None,
                       'batch_late_fraction':probabilities.get('aggregate_workload') if aggregate else None,
                       'required_workers':needed,'extra_workers':extra,'paid_shift_hours_per_worker':paid_hours,
                       'paid_labor_brl':paid,'loaded_labor_brl':paid*(1+s.team.employer_addon_pct/100) if paid is not None and s.team.employer_addon_pct is not None else None,
                       'extra_staff_cost_brl':extra*paid_hours*wage if extra is not None and wage is not None else None},
            'orders':[] if aggregate else rows,'batch':rows[0] if aggregate and rows else None,'products':[{'product_id':k,**v} for k,v in totals.items()],
            'finance':finance,'wage_reference':reference,'simulations':rounds,'requested_simulations':s.simulations,'simulation_runs_performed':rounds if complete else 0,'seed':s.seed,'warnings':warnings}
