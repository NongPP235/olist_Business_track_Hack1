"""Build local demand proxies using only approved purchases before the planning cutoff."""
from pathlib import Path
from datetime import datetime,timezone
import json
import os
import pandas as pd
from domain.operations import Scenario,evaluate
from domain.assumptions import PRESETS,make_assumed_scenario
from domain.queue_readiness import PROJECTION_VERSION,projection_signature,readiness_projection
from ml.loss_evidence import DEFAULT_SOURCE

ROOT=Path(__file__).resolve().parents[1]


def historical_evidence(orders,items,products,translation,cutoff):
    cutoff=pd.Timestamp(cutoff)
    orders=orders.copy()
    for key in ['order_purchase_timestamp','order_approved_at']:
        orders[key]=pd.to_datetime(orders[key],errors='coerce')
    known=orders[orders.order_purchase_timestamp.lt(cutoff)&orders.order_approved_at.lt(cutoff)
                 &orders.order_purchase_timestamp.ge(cutoff-pd.Timedelta(days=28))]
    history=items.merge(known[['order_id','order_purchase_timestamp','order_approved_at']],on='order_id',validate='many_to_one')
    catalog=products.merge(translation,on='product_category_name',how='left',validate='many_to_one')
    catalog['category']=catalog.product_category_name_english.fillna('uncategorized')
    history=history.merge(catalog[['product_id','category']],on='product_id',validate='many_to_one')
    history['recent']=history.order_purchase_timestamp.ge(cutoff-pd.Timedelta(days=7))
    history['seller_sku']=history.seller_id+':'+history.product_id
    stats=history.groupby(['seller_id','product_id']).agg(units_28d=('order_item_id','size'),units_7d=('recent','sum'),median_freight=('freight_value','median'))
    seller_sku={sid+':'+pid:{'units_28d':int(row.units_28d),'units_7d':int(row.units_7d),'median_freight':float(row.median_freight)} for (sid,pid),row in stats.iterrows()}
    def category_stats(keys):
        grouped=history.groupby(keys).agg(units_28d=('order_item_id','size'),units_7d=('recent','sum'),sku_count=('seller_sku','nunique'),median_freight=('freight_value','median'))
        result={}
        for key,row in grouped.iterrows():
            name=':'.join(key) if isinstance(key,tuple) else key
            result[name]={'units_28d':int(row.units_28d),'units_7d':int(row.units_7d),
                          'daily_units_per_sku':float(row.units_28d)/(max(1,row.sku_count)*28),'median_freight':float(row.median_freight)}
        return result
    categories=category_stats('category');seller_categories=category_stats(['seller_id','category'])
    observed=catalog[catalog.product_id.isin(history.product_id)]
    observed=observed.copy()
    observed['volume']=observed.product_length_cm*observed.product_height_cm*observed.product_width_cm
    medians=observed.groupby('category').agg(weight=('product_weight_g','median'),volume=('volume','median'))
    for category,row in medians.iterrows():
        categories[category].update(median_weight=float(row.weight) if pd.notna(row.weight) else None,
                                    median_volume=float(row.volume) if pd.notna(row.volume) else None)
    max_purchase=history.order_purchase_timestamp.max();max_approval=history.order_approved_at.max()
    return {'version':'assumptions-1','cutoff':cutoff.isoformat(),'lookback_days':28,'recent_days':7,'horizon_days':4,
            'catalog':{row.product_id:{'category':row.category} for row in catalog.itertuples()},
            'seller_sku':seller_sku,'seller_category':seller_categories,'categories':categories,
            'global_median_freight':float(history.freight_value.median()) if len(history) else 15.,
            'checks':{'purchase_before_cutoff':bool(pd.isna(max_purchase) or max_purchase<cutoff),
                      'approval_before_cutoff':bool(pd.isna(max_approval) or max_approval<cutoff)},
            'history_rows':len(history),'history_orders':int(history.order_id.nunique()),
            'last_purchase_used':max_purchase.isoformat() if pd.notna(max_purchase) else None,
            'last_approval_used':max_approval.isoformat() if pd.notna(max_approval) else None}


def build(source=None):
    src=Path(source or os.environ.get('OLIST_DATA_DIR',str(DEFAULT_SOURCE)))
    operations=json.loads((ROOT/'artifacts/operations_data.json').read_text(encoding='utf-8'))
    evidence=historical_evidence(pd.read_csv(src/'olist_orders_dataset.csv'),pd.read_csv(src/'olist_order_items_dataset.csv'),
        pd.read_csv(src/'olist_products_dataset.csv'),pd.read_csv(src/'product_category_name_translation.csv'),operations['as_of'])
    assert all(evidence['checks'].values())
    (ROOT/'artifacts/operations_assumptions.json').write_text(json.dumps(evidence,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    results={};coverage=0;totals={p['key']:{'shops':0,'orders':0,'units':0,'expected_late_orders':0.,'shortage_units':0,'seller_loss_brl':0.} for p in PRESETS}
    for sid,profile in operations['profiles'].items():
        raw=Scenario.model_validate(profile['scenario'])
        for preset in PRESETS:
            scenario=make_assumed_scenario(raw,preset['key'],evidence);coverage+=len(scenario.products)
            if not scenario.orders:continue
            result=evaluate(scenario)
            assert result['complete'] and result['finance']['seller_loss_brl'] is not None
            row={**readiness_projection(scenario,result,operations['as_of']),
                 'seller_loss_brl':result['finance']['seller_loss_brl'],
                 'paid_labor_brl':result['summary']['paid_labor_brl'],'workers':scenario.team.workers,
                 'overdue_orders':scenario.assumptions.overdue_orders}
            results.setdefault(sid,{})[preset['key']]=row
            total=totals[preset['key']];total['shops']+=1
            for key in ['orders','units','expected_late_orders','shortage_units','seller_loss_brl']:total[key]+=row[key]
    report={'generated_at':datetime.now(timezone.utc).isoformat(),'history_cutoff':evidence['cutoff'],
            'queue_projection_version':PROJECTION_VERSION,'queue_projection_signature':projection_signature(ROOT),
            'catalog_products':len(evidence['catalog']),'seller_profiles':len(operations['profiles']),
            'filled_product_occurrences_across_presets':coverage,'active_sellers':len(results),
            'presets':PRESETS,'totals':totals,'seller_results':results,'history_checks':evidence['checks'],
            'notice':'Assumed stock, reservation proxies, labor and finance; original orders/deadlines unchanged; no observed causal profit.'}
    (ROOT/'artifacts/operations_scenario_results.json').write_text(json.dumps(report,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    print(json.dumps({k:report[k] for k in ['catalog_products','seller_profiles','filled_product_occurrences_across_presets','active_sellers','totals']},ensure_ascii=False,indent=2))
    return report
