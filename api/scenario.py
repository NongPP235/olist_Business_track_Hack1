"""Scenario arithmetic. These are assumptions, never measured treatment effects."""
import math
import pandas as pd


def staffing(units, packers, minutes, hours, utilization, wage, days=4):
    required = math.ceil(units * minutes / (days * hours * 60 * utilization))
    extra = max(required - packers, 0)
    return {'required_packers':required, 'extra_packers':extra,
            'labor_cost_brl':extra * days * hours * wage}


def simulate(data, settings):
    selected = data['sellers'][:settings.top_n]
    ids = {s['seller_id'] for s in selected}
    orders = pd.DataFrame(data['simulation_orders'])
    delivered = pd.to_datetime(orders.delivered_at)
    estimated = pd.to_datetime(orders.estimated_at)
    eligible = orders.seller_id.isin(ids) & orders.late_handoff.eq(1)
    saved = orders.handoff_days.clip(lower=0, upper=settings.reduction_days).where(eligible, 0)
    new_delivery = delivered - pd.to_timedelta(saved * settings.passthrough, unit='D')
    late_before = delivered.dt.normalize().gt(estimated.dt.normalize())
    late_after = new_delivery.dt.normalize().gt(estimated.dt.normalize())
    prevented = int((late_before & ~late_after).sum())
    labor = sum(staffing(s['planning_upper_units'], settings.packers_available,
                settings.minutes_per_unit, settings.hours_per_day, settings.utilization,
                settings.hourly_wage)['labor_cost_brl'] for s in selected)
    saving = prevented * settings.service_cost
    event_net = saving - labor - settings.other_cost
    annual = event_net * settings.events - settings.implementation_cost - 12 * settings.monthly_cost
    return {'evidence':'retrospective_scenario_not_causal', 'eligible_orders':len(orders),
            'selected_sellers':len(selected), 'helped_order_candidates':int(eligible.sum()),
            'baseline_late':int(late_before.sum()), 'simulated_late':int(late_after.sum()),
            'prevented':prevented, 'service_saving_brl':saving, 'labor_cost_brl':labor,
            'net_per_event_brl':event_net, 'net_12m_brl':annual,
            'no_help_net_12m_brl':0, 'assumptions':settings.model_dump()}
