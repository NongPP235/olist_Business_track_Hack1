"""Build seller-impact evidence from observations known before the campaign issue date.

No causal estimate of unpreparedness, cancellation or profit is learned here.
Reviews describe associations among reviewed, already delivered single-seller orders.
"""
from pathlib import Path
from datetime import datetime, timezone
import os
import json
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_SOURCE=Path(r'C:\Users\User\Documents\Hack1_Track_KKBS\Brazilian E-Commerce Public Dataset by Olist-20261118T111213Z-1-001\Brazilian E-Commerce Public Dataset by Olist')


def review_summary(frame):
    reviewed=frame[frame.review_score.notna() & frame.review_answer_timestamp.ge(frame.delivered_at)]
    n=len(reviewed)
    return {'reviewed_orders':n,'low_score_orders':int(reviewed.review_score.le(2).sum()),
            'low_score_rate':float(reviewed.review_score.le(2).mean()) if n else None,
            'mean_score':float(reviewed.review_score.mean()) if n else None}


def summarize(arrivals, handoffs):
    n=len(arrivals);h=len(handoffs)
    return {'delivered_orders':n,'late_arrival_orders':int(arrivals.late_arrival.sum()),
            'late_arrival_rate':float(arrivals.late_arrival.mean()) if n else None,
            'handoff_orders':h,'late_handoff_orders':int(handoffs.late_handoff.sum()),
            'late_handoff_rate':float(handoffs.late_handoff.mean()) if h else None,
            'late_arrival_reviews':review_summary(arrivals[arrivals.late_arrival]),
            'on_time_reviews':review_summary(arrivals[~arrivals.late_arrival])}


def build(artifacts=ROOT/'artifacts', source=None):
    artifacts=Path(artifacts)
    source=Path(source or os.environ.get('OLIST_DATA_DIR',str(DEFAULT_SOURCE)))
    dashboard=json.loads((artifacts/'dashboard.json').read_text(encoding='utf-8'))
    issue=pd.Timestamp(dashboard['model_card']['config']['issue_date'])
    start=issue-pd.Timedelta(days=56)
    orders=pd.read_csv(source/'olist_orders_dataset.csv')
    items=pd.read_csv(source/'olist_order_items_dataset.csv')
    reviews=pd.read_csv(source/'olist_order_reviews_dataset.csv')
    names={'order_purchase_timestamp':'purchased_at','order_approved_at':'approved_at',
           'order_delivered_carrier_date':'carrier_at','order_delivered_customer_date':'delivered_at',
           'order_estimated_delivery_date':'estimated_at'}
    orders=orders.rename(columns=names)
    for col in names.values():orders[col]=pd.to_datetime(orders[col],errors='coerce')
    items['shipping_limit_date']=pd.to_datetime(items.shipping_limit_date,errors='coerce')
    reviews['review_answer_timestamp']=pd.to_datetime(reviews.review_answer_timestamp,errors='coerce')
    # Aggregate items first; one review per order as of issue time, not the future latest review.
    order_items=items.groupby('order_id',as_index=False).agg(seller_id=('seller_id','first'),n_sellers=('seller_id','nunique'),gmv=('price','sum'),deadline=('shipping_limit_date','min'))
    review_asof=(reviews[reviews.review_answer_timestamp.lt(issue)&reviews.review_score.between(1,5)]
                 .sort_values(['review_answer_timestamp','review_id','review_score'],kind='stable').drop_duplicates('order_id',keep='last'))
    fact=orders.merge(order_items,on='order_id',validate='one_to_one').merge(review_asof[['order_id','review_score','review_answer_timestamp']],on='order_id',how='left',validate='one_to_one')
    recent=fact[fact.purchased_at.ge(start)&fact.purchased_at.lt(issue)&fact.n_sellers.eq(1)].copy()
    handoffs=recent[recent.approved_at.notna()&recent.carrier_at.lt(issue)&recent.carrier_at.ge(recent.approved_at)&recent.approved_at.ge(recent.purchased_at)&recent.deadline.ge(recent.approved_at)].copy()
    handoffs['late_handoff']=handoffs.carrier_at.gt(handoffs.deadline)
    arrivals=recent[recent.approved_at.notna()&recent.delivered_at.lt(issue)&recent.delivered_at.ge(recent.carrier_at)&recent.carrier_at.ge(recent.approved_at)&recent.approved_at.ge(recent.purchased_at)&recent.estimated_at.ge(recent.purchased_at.dt.normalize())].copy()
    arrivals['late_arrival']=arrivals.delivered_at.dt.normalize().gt(arrivals.estimated_at.dt.normalize())
    overall=summarize(arrivals,handoffs)
    overall_rate=overall['late_arrival_rate'] or 0.0
    # Average merchandise value belongs to this seller; multi-seller baskets are not copied whole.
    seller_orders=items.groupby(['order_id','seller_id'],as_index=False).price.sum().rename(columns={'price':'gmv'})
    seller_orders=seller_orders.merge(orders[['order_id','purchased_at']],on='order_id',validate='many_to_one')
    past=seller_orders[seller_orders.purchased_at.lt(issue)]
    recent_values=past[past.purchased_at.ge(start)].groupby('seller_id').gmv.mean()
    fallback_values=past.groupby('seller_id').gmv.mean()
    groups_a={sid:f for sid,f in arrivals.groupby('seller_id')};groups_h={sid:f for sid,f in handoffs.groupby('seller_id')}
    profiles=[]
    for seller in dashboard['sellers']:
        sid=seller['seller_id']
        hist=summarize(groups_a.get(sid,arrivals.iloc[:0]),groups_h.get(sid,handoffs.iloc[:0]))
        price=recent_values.get(sid,fallback_values.get(sid,None))
        hist['smoothed_late_arrival_rate']=(hist['late_arrival_orders']+20*overall_rate)/(hist['delivered_orders']+20)
        profiles.append({'seller_id':sid,'seller_city':seller['seller_city'],'seller_state':seller['seller_state'],'priority_rank':seller['priority_rank'],
                         'history':hist,'defaults':{'orders':float(seller['predicted_orders']),
                         'average_order_value':float(price) if pd.notna(price) else None,
                         'late_arrival_pct':hist['smoothed_late_arrival_rate']*100,
                         'price_source':'past_56d_seller_merchandise' if sid in recent_values.index else 'all_pre_issue_seller_merchandise',
                         'volume_source':dashboard['model_card']['demand_selected']['y_orders']}})
    checks={'unique_order_fact':fact.order_id.is_unique,'single_seller_arrivals':bool(arrivals.n_sellers.eq(1).all()),
            'arrivals_known_before_issue':bool(arrivals.delivered_at.lt(issue).all()),
            'handoffs_known_before_issue':bool(handoffs.carrier_at.lt(issue).all()),
            'reviews_known_before_issue':bool(review_asof.review_answer_timestamp.lt(issue).all()),
            'no_future_purchases':bool(recent.purchased_at.lt(issue).all()),
            'seller_gmv_not_duplicated':abs(float(seller_orders.gmv.sum())-float(items.price.sum()))<.01,
            'profiles_match_known_sellers':len(profiles)==len(dashboard['sellers'])}
    if not all(checks.values()):raise AssertionError(checks)
    result={'generated_at':datetime.now(timezone.utc).isoformat(),'as_of':issue.isoformat(),'period_start':start.isoformat(),
            'global_history':overall,'profiles':profiles,'checks':checks,
            'volume_test_wape':next(m['WAPE'] for m in dashboard['test_metrics'] if m['task']=='y_orders' and m['method']=='selected'),
            'methodology':{'cohort':'purchases in 56 days before issue; valid single-seller completed observations known before issue',
                           'reviews':'latest review known before issue, answered after delivery; reviewed orders only',
                           'rate_prior_orders':20,'causal_effect_estimated':False,'financial_inputs_from_dataset':False,
                           'limitations':['unpreparedness and true inventory/capacity are not observed','completed-order and review-response selection bias',
                           'late arrival can follow either timely or late seller handoff','GMV exposure is not lost revenue','no observed cancellation reason, refund cost, margin or platform take rate']}}
    (artifacts/'loss_evidence.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf-8')
    print(json.dumps({'profiles':len(profiles),'history':overall,'checks':checks},ensure_ascii=False),flush=True)
    return result


if __name__=='__main__':build()
