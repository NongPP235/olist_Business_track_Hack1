"""Freeze historical approved/unhanded orders without exposing future outcomes."""
from pathlib import Path
from datetime import datetime,timezone
import json
import os
import math
import pandas as pd
from domain.operations import size_estimate,WAGES
from ml.loss_evidence import DEFAULT_SOURCE

ROOT=Path(__file__).resolve().parents[1]


def destinations_by_order(orders,customers):
    """Keep the customer's destination on the order; never use the seller origin."""
    joined=orders[['order_id','customer_id']].merge(
        customers[['customer_id','customer_state']],on='customer_id',how='left',validate='many_to_one')
    return {r.order_id:str(r.customer_state).strip().upper() if pd.notna(r.customer_state) and str(r.customer_state).strip() else None
            for r in joined.itertuples()}


def build(source=None):
    src=Path(source or os.environ.get('OLIST_DATA_DIR',str(DEFAULT_SOURCE)))
    dashboard=json.loads((ROOT/'artifacts/dashboard.json').read_text(encoding='utf-8'))
    issue=pd.Timestamp(dashboard['model_card']['config']['issue_date'])
    orders=pd.read_csv(src/'olist_orders_dataset.csv')
    customers=pd.read_csv(src/'olist_customers_dataset.csv',usecols=['customer_id','customer_state'])
    destinations=destinations_by_order(orders,customers)
    items=pd.read_csv(src/'olist_order_items_dataset.csv')
    products=pd.read_csv(src/'olist_products_dataset.csv')
    sellers=pd.read_csv(src/'olist_sellers_dataset.csv')
    trans=pd.read_csv(src/'product_category_name_translation.csv')
    for col in ['order_purchase_timestamp','order_approved_at','order_delivered_carrier_date']:
        orders[col]=pd.to_datetime(orders[col],errors='coerce')
    items['shipping_limit_date']=pd.to_datetime(items.shipping_limit_date,errors='coerce')
    prod=products.merge(trans,on='product_category_name',how='left',validate='many_to_one')
    catalog={}
    for p in prod.to_dict('records'):
        weight=float(p['product_weight_g']) if pd.notna(p['product_weight_g']) else None
        dims=[p['product_length_cm'],p['product_width_cm'],p['product_height_cm']]
        volume=float(math.prod(dims)) if all(pd.notna(x) for x in dims) else None
        cat=p['product_category_name_english'] if pd.notna(p.get('product_category_name_english')) else 'uncategorized'
        catalog[p['product_id']]={'product_id':p['product_id'],'name':cat+' · '+p['product_id'][:8],
                                  'weight_g':weight,'volume_cm3':volume,**size_estimate(weight,volume),
                                  'time_source':'estimated','stock_source':'unknown','on_hand':None,'reserved_other':None,'reserved_for_plan':None,'inbound':[]}
    f=items.merge(orders[['order_id','order_purchase_timestamp','order_approved_at','order_delivered_carrier_date']],on='order_id',validate='many_to_one')
    past=f[f.order_purchase_timestamp.lt(issue)]
    known_orders=orders[orders.order_purchase_timestamp.lt(issue)&orders.order_approved_at.lt(issue)&orders.order_approved_at.ge(orders.order_purchase_timestamp)&(orders.order_delivered_carrier_date.isna()|orders.order_delivered_carrier_date.ge(issue))]
    pending=items[items.order_id.isin(known_orders.order_id)].merge(known_orders[['order_id','order_approved_at']],on='order_id',validate='many_to_one')
    missing_deadline=int(pending.shipping_limit_date.isna().sum())
    pending=pending[pending.shipping_limit_date.notna()]
    # One unit per original item row; preserve seller-specific line prices.
    lines=pending.groupby(['seller_id','order_id','product_id'],as_index=False).agg(quantity=('order_item_id','size'),unit_price=('price','mean'),deadline=('shipping_limit_date','min'))
    last_prices=past.groupby(['seller_id','product_id']).price.mean()
    history=past[past.order_purchase_timestamp.ge(issue-pd.Timedelta(days=28))].copy()
    history['day']=history.order_purchase_timestamp.dt.normalize()
    history['work']=history.product_id.map(lambda k:catalog[k]['minutes_mode'])
    daily=history.groupby(['seller_id','day']).agg(work=('work','sum'),orders=('order_id','nunique'))
    known={s['seller_id']:s for s in dashboard['sellers']}
    seller_groups={k:g for k,g in lines.groupby('seller_id')}
    profiles={}; queue=[]
    for seller in sellers.to_dict('records'):
        sid=seller['seller_id'];g=seller_groups.get(sid,lines.iloc[:0]); jobs=[];pids=[]
        for oid,og in g.groupby('order_id'):
            jobs.append({'order_id':oid,'deadline':og.deadline.min().isoformat(),'status':'pending','destination_state':destinations.get(oid),
                         'lines':[{'product_id':r.product_id,'quantity':int(r.quantity),'prepared':0,'unit_price':float(r.unit_price)} for r in og.itertuples()]})
            pids.extend(og.product_id.tolist())
        jobs.sort(key=lambda o:(o['deadline'],o['order_id']))
        forecast=known.get(sid)
        if not pids and forecast:
            pids=[p['product_id'] for p in dashboard['sku'] if p['seller_id']==sid][:20]
        ps=[]
        for pid in dict.fromkeys(pids):
            c=dict(catalog[pid]);c['price']=float(last_prices.get((sid,pid),0));ps.append(c)
        workloads=[]
        if sid in daily.index.get_level_values(0):
            sd=daily.loc[sid]
            sd=(sd.work+2*sd.orders).reindex(pd.date_range(issue-pd.Timedelta(days=28),periods=28,freq='D'),fill_value=0)
            workloads=sd.tolist()
        workers=max(1,math.ceil(float(pd.Series(workloads or [0]).quantile(.9))/(6*60*.75)))
        workers=min(workers,50)
        scenario={'title':seller['seller_city']+' · '+sid[:8],'seller_id':sid,'source':'dataset_replay','source_as_of':issue.isoformat(),
                  'start_at':(issue+pd.Timedelta(hours=8)).isoformat(),'timezone':'America/Sao_Paulo','mode':'detailed','products':ps,'orders':jobs,
                  'team':{'workers':workers,'hours_per_day':6,'days':4,'utilization':.75,'wage_per_hour':WAGES.get(issue.year,{}).get('hourly'),'overhead_minutes':2,'source':'estimated'},'finance':{}}
        profile={'seller_id':sid,'city':seller['seller_city'],'state':seller['seller_state'],'scenario':scenario,
                 'historical_risk_score':float(forecast['risk_score']) if forecast else None,
                 'forecast_orders':float(forecast['predicted_orders']) if forecast else None,
                 'forecast_units':float(forecast['predicted_units']) if forecast else None,
                 'team_basis':'p90 of pre-issue 28 calendar-day workload; 6h/day at 75%; estimated, not actual staff',
                 'notes':['สถานะเตรียมสินค้าและสต็อกจริงไม่อยู่ใน Dataset','ใช้เวลา local ในข้อมูลเป็นสมมติฐาน; ตรวจเขตเวลาก่อนใช้','ไม่ได้ใช้ final order_status เพื่ออ้างว่าเป็นสถานะ ณ วันวางแผน']}
        profiles[sid]=profile
        if jobs:
            queue.append({'seller_id':sid,'city':seller['seller_city'],'state':seller['seller_state'],'order_count':len(jobs),
                          'units':sum(l['quantity'] for o in jobs for l in o['lines']),'product_count':len(ps),'nearest_deadline':jobs[0]['deadline'],
                          'historical_risk_score':profile['historical_risk_score'],'assumed_workers':workers,'stock_status':'unknown'})
    queue.sort(key=lambda s:(s['nearest_deadline'],-(s['historical_risk_score'] or 0)))
    checks={'approved_before_issue':bool(known_orders.order_approved_at.lt(issue).all()),
            'purchased_before_issue':bool(known_orders.order_purchase_timestamp.lt(issue).all()),
            'no_handoff_known_before_issue':bool((known_orders.order_delivered_carrier_date.isna()|known_orders.order_delivered_carrier_date.ge(issue)).all()),
            'units_reconcile':sum(s['units'] for s in queue)==len(pending),'seller_order_rows_unique':len({(r.seller_id,r.order_id,r.product_id) for r in lines.itertuples()})==len(lines)}
    assert all(checks.values()),checks
    open_jobs=[o for p in profiles.values() for o in p['scenario']['orders']]
    destination_coverage={'source':'olist_orders_dataset.customer_id -> olist_customers_dataset.customer_id -> customer_state',
                          'seller_orders':len(open_jobs),'with_destination':sum(o['destination_state'] is not None for o in open_jobs),
                          'missing_destination':sum(o['destination_state'] is None for o in open_jobs),
                          'states':sorted({o['destination_state'] for o in open_jobs if o['destination_state']})}
    result={'as_of':issue.isoformat(),'generated_at':datetime.now(timezone.utc).isoformat(),'queue':queue,'profiles':profiles,'checks':checks,
            'destination_coverage':destination_coverage,
            'summary':{'catalog_sellers':len(sellers),'sellers_with_open_observations':len(queue),'seller_orders':sum(s['order_count'] for s in queue),
                       'customer_orders':int(pending.order_id.nunique()),'units':len(pending),'excluded_missing_deadline_items':missing_deadline},
            'limitations':['Historical reconstruction from approval/handoff timestamps; no full cancellation/status event log',
                           'All preparation, stock, reservations, capacity and true costs need confirmation','No future order IDs or future reviews used',
                           'Existing demand holdout WAPE 83.04%; forecasts are separate from received orders']}
    (ROOT/'artifacts/operations_data.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    print(json.dumps({'summary':result['summary'],'checks':checks},ensure_ascii=False),flush=True)
    from ml.assumption_data import build as build_assumptions
    build_assumptions(src)
    return result


if __name__=='__main__':build()
