"""Deterministic what-if inputs, derived from historical demand rather than real stock."""
import math
import random
from .operations import Scenario,Assumptions,Finance,size_estimate,epoch

PRESETS=[
 {'key':'trend','label':'ตามแนวโน้ม','description':'สมมติว่ามีของรองรับงานปัจจุบัน พร้อมกันสินค้าให้ยอดจองที่ประมาณจากแนวโน้มย้อนหลัง'},
 {'key':'tight','label':'สต็อกตึงตัว','description':'ลดสัดส่วนสินค้าที่มี โดยสินค้าขนาดใหญ่ตึงตัวกว่า เพิ่มยอดจองและเวลาแพ็กในช่วงงานเร่ง'},
 {'key':'ready','label':'เตรียมพร้อม','description':'กันสต็อกให้งานปัจจุบันและยอดจอง พร้อมเติม buffer และเพิ่มกำลังคนตามภาระงาน'}
]


def round_units(value):
    return max(0,int(math.floor(value+.5)))


def demand_basis(product,seller_id,evidence):
    catalog=evidence['catalog'].get(product.product_id,{})
    category=catalog.get('category','uncategorized')
    hist=evidence['seller_sku'].get(f'{seller_id}:{product.product_id}',{})
    fallback=evidence['seller_category'].get(f'{seller_id}:{category}') or evidence['categories'].get(category,{})
    u28=int(hist.get('units_28d',0));u7=int(hist.get('units_7d',0))
    weight=u28/(u28+5)
    rate=weight*u28/28+(1-weight)*float(fallback.get('daily_units_per_sku',1/28))
    trend_hist=hist if u28>=4 else fallback
    prior=max(0,float(trend_hist.get('units_28d',0))-float(trend_hist.get('units_7d',0)))/21
    recent=float(trend_hist.get('units_7d',0))/7
    trend=max(.5,min(2.,(recent+.05)/(prior+.05)))
    projected=rate*4*(.5+.5*trend)
    freight=float(hist.get('median_freight',fallback.get('median_freight',evidence['global_median_freight'])))
    return {'units_28d':u28,'units_7d':u7,'daily_rate':round(rate,6),'trend_factor':round(trend,4),
            'projected_units_4d':round(projected,4),'reference_freight':round(freight,2),
            'history_source':'seller_sku_blended' if hist else 'category_fallback','category':category}


def make_assumed_scenario(original:Scenario,key:str,evidence:dict):
    preset=next((p for p in PRESETS if p['key']==key),None)
    if preset is None:raise ValueError('Unknown assumption preset')
    s=original.model_copy(deep=True)
    needs={p.product_id:0 for p in s.products}
    for order in s.orders:
        if order.status=='pending':
            for line in order.lines:needs[line.product_id]+=line.quantity-line.prepared
    if s.mode=='aggregate':needs.update(s.aggregate_quantities)
    basis={};total_work=0;freights=[];unit_times=[];required_people=1
    cover={'small':7,'medium':4,'large':2,'unknown':3}
    coverage={'small':.85,'medium':.7,'large':.5,'unknown':.65}
    slowdown={'small':1.1,'medium':1.25,'large':1.4,'unknown':1.3}
    for p in s.products:
        h=demand_basis(p,s.seller_id,evidence);basis[p.product_id]=h
        timing=size_estimate(p.weight_g,p.volume_cm3)
        if timing['size_group']=='unknown':
            fallback=evidence['categories'].get(str(h['category']),{})
            timing=size_estimate(fallback.get('median_weight'),fallback.get('median_volume'))
            h['size_basis']='category_median'
        else:h['size_basis']='product_dimensions'
        p.size_group=timing['size_group']
        factor=slowdown[p.size_group] if key=='tight' else 1
        for field in ['minutes_low','minutes_mode','minutes_high']:setattr(p,field,round(timing[field]*factor,2))
        p.time_source='estimated'
        p.people_per_unit=2 if (p.weight_g or 0)>=15000 or (p.volume_cm3 or 0)>=100000 else 1
        required_people=max(required_people,p.people_per_unit)
        demand=needs.get(p.product_id,0)
        expected=float(h['projected_units_4d'])
        other=round_units(expected*(1.5 if key=='tight' else .5))
        buffer=round_units(float(h['daily_rate'])*cover[p.size_group])
        gross=demand+round_units(expected*.5)+buffer
        if key=='tight':
            amount=gross*coverage[p.size_group]
            # Seeded discrete rounding avoids making every one-unit SKU either absent or present.
            fraction=amount-math.floor(amount)
            gross=math.floor(amount)+(random.Random(f'{s.seed}:{s.seller_id}:{p.product_id}:tight').random()<fraction)
        elif key=='ready':gross=demand+other+max(buffer,1,math.ceil(expected*.5))
        p.on_hand=min(50000,int(gross));p.reserved_other=min(50000,other)
        p.reserved_for_plan=max(0,min(demand,p.on_hand-other));p.stock_source='assumed';p.inbound=[]
        p.variable_cost=round(p.price*.75,2)
        h['assumed_variable_cost']=p.variable_cost
        h['assumed_other_reservations']=p.reserved_other
        h['stock_rule']='stress_coverage' if key=='tight' else 'backlog_plus_reservations_and_buffer'
        total_work+=demand*p.minutes_mode*p.people_per_unit
        for _ in range(demand):freights.append(float(h['reference_freight']));unit_times.append(p.minutes_mode)
    count=s.aggregate_order_count if s.mode=='aggregate' else len([o for o in s.orders if o.status!='shipped'])
    total_work+=count*s.team.overhead_minutes
    base=max(1,s.team.workers or 1)
    if key=='ready':
        s.team.utilization=.85
        capacity=s.team.hours_per_day*s.team.days*60*s.team.utilization
        s.team.workers=min(50,max(base+1,required_people,math.ceil(total_work/max(capacity,1))))
    elif key=='tight':s.team.workers=max(1,round_units(base*.8));s.team.utilization=.65
    else:s.team.workers=base;s.team.utilization=.75
    s.team.source='estimated';s.team.employer_addon_pct=0
    mean_freight=sum(freights)/len(freights) if freights else evidence['global_median_freight']
    mean_time=sum(unit_times)/len(unit_times) if unit_times else 6
    # Finance constants stay the same across cases to isolate operational assumptions.
    # Use base-size timing for rework so the stress scenario does not silently change unit costs.
    base_time=sum(size_estimate(p.weight_g,p.volume_cm3)['minutes_mode']*needs.get(p.product_id,0) for p in s.products)/max(1,sum(needs.values()))
    s.finance=Finance(lost_sales_pct=20,margin_pct=25,handling_per_late=3,
        expedite_per_late=round(mean_freight*.35,2),penalty_per_late=0,refund_fee_per_lost=0,
        extra_labor_minutes_per_late=round(base_time*.25,2),commission_pct=10)
    overdue=sum(epoch(o.deadline,s)<epoch(s.start_at,s) for o in s.orders if o.status!='shipped')
    s.assumptions=Assumptions(key=key,label=preset['label'],description=preset['description'],
        history_cutoff=evidence['cutoff'],product_basis=basis,overdue_orders=overdue,
        reservation_note='ยอดจองให้งานอื่นเป็น proxy ของความต้องการใหม่ 4 วัน จากยอดซื้อที่อนุมัติแล้วก่อนวันตัด 7/28 วัน ไม่ใช่ยอดจองจริง และไม่บวกออเดอร์ในแผนซ้ำ',
        finance_note='สมมติ: ต้นทุนสินค้า 75% ของราคาขาย, เสียยอดขายจากงานช้า 20%, กำไรส่วนเกิน 25%, ประสานงาน R$3/งาน, ส่งเร่งเพิ่ม 35% ของค่าส่งอ้างอิงย้อนหลัง, แรงงานแก้เพิ่ม 25% ของเวลาแพ็ก, ค่าปรับ/คืน 0, GP 10%, ใช้ค่าจ้างฐานเท่านั้น')
    return Scenario.model_validate(s.model_dump())
