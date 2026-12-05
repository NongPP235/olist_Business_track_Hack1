"""Seller-first, explicitly assumed loss scenario. Historical GMV is exposure, not loss."""
from functools import lru_cache
from pathlib import Path
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

router=APIRouter(prefix='/api/loss',tags=['Seller impact'])


@lru_cache
def evidence():
    path=Path(__file__).resolve().parents[1]/'artifacts/loss_evidence.json'
    if not path.exists():raise HTTPException(503,'Loss evidence is missing; run python scripts/run.py evidence.')
    return json.loads(path.read_text(encoding='utf-8'))


def profile(seller_id):
    found=next((p for p in evidence()['profiles'] if p['seller_id']==seller_id),None)
    if found is None:raise HTTPException(404,'Seller not found in the historical prediction cohort')
    return found


@router.get('/evidence')
def get_evidence(seller_id:str|None=None):
    d=evidence()
    selected=profile(seller_id) if seller_id else d['profiles'][0]
    return {k:d[k] for k in ['as_of','period_start','global_history','methodology','volume_test_wape']} | {
        'profile':selected,'sellers':[{k:p[k] for k in ['seller_id','seller_city','seller_state','priority_rank']} for p in d['profiles']]}


class LossSettings(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
    seller_id:str
    orders:float=Field(ge=0,le=1e7)
    average_order_value:float=Field(ge=0,le=1e7)
    late_arrival_pct:float=Field(ge=0,le=100)
    lost_sales_pct:float|None=Field(None,ge=0,le=100)
    seller_margin_pct:float|None=Field(None,ge=0,le=100)
    handling_cost_per_late:float|None=Field(None,ge=0,le=1e6)
    platform_commission_pct:float|None=Field(None,ge=0,le=100)


def calculate(settings:LossSettings):
    # Validate membership, but never convert the classifier's ANY-late-window score
    # into a per-order delay rate. The rate here is an explicit scenario input.
    profile(settings.seller_id)
    late=settings.orders*settings.late_arrival_pct/100
    exposure=late*settings.average_order_value
    lost_orders=late*settings.lost_sales_pct/100 if settings.lost_sales_pct is not None else None
    lost_sales=lost_orders*settings.average_order_value if lost_orders is not None else None
    lost_margin=lost_sales*settings.seller_margin_pct/100 if lost_sales is not None and settings.seller_margin_pct is not None else None
    handling=late*settings.handling_cost_per_late if settings.handling_cost_per_late is not None else None
    seller_loss=lost_margin+handling if lost_margin is not None and handling is not None else None
    platform_loss=lost_sales*settings.platform_commission_pct/100 if lost_sales is not None and settings.platform_commission_pct is not None else None
    return {'evidence_type':'assumption_based_seller_loss_scenario','late_orders':late,
            'merchandise_value_exposed_brl':exposure,'lost_orders_scenario':lost_orders,
            'lost_sales_scenario_brl':lost_sales,'lost_margin_scenario_brl':lost_margin,
            'extra_handling_scenario_brl':handling,'seller_loss_scenario_brl':seller_loss,
            'platform_commission_loss_scenario_brl':platform_loss,
            'financial_inputs_complete':seller_loss is not None,'assumptions':settings.model_dump(),
            'scope':'one four-day campaign; seller contribution after variable costs and platform fees; added handling excludes costs already in margin',
            'warnings':['exposure is not realized revenue loss','review associations are not causal estimates','do not sum seller and platform impacts']}


@router.post('/estimate')
def estimate(settings:LossSettings):
    return calculate(settings)
