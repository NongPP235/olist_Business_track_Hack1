"""Traceable queue projections from the same received-work scenarios as the workspace."""
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from domain.operations import epoch

PROJECTION_VERSION=1


def projection_signature(root):
    root=Path(root)
    names=['artifacts/operations_data.json','artifacts/operations_assumptions.json',
           'domain/operations.py','domain/assumptions.py','domain/queue_readiness.py']
    digest=sha256()
    for name in names:
        digest.update(name.encode('utf-8'));digest.update((root/name).read_bytes())
    return digest.hexdigest()


def deadline_summary(scenario,as_of):
    cutoff=epoch(datetime.fromisoformat(as_of),scenario)
    orders=[o for o in scenario.orders if o.status=='pending']
    overdue=[o for o in orders if epoch(o.deadline,scenario)<cutoff]
    upcoming=[o for o in orders if epoch(o.deadline,scenario)>=cutoff]
    nearest=min(orders,key=lambda o:epoch(o.deadline,scenario)) if orders else None
    next_future=min(upcoming,key=lambda o:epoch(o.deadline,scenario)) if upcoming else None
    return {'overdue_orders':len(overdue),'upcoming_orders':len(upcoming),
            'deadline_status':'overdue' if overdue else 'not_overdue',
            'nearest_deadline':nearest.deadline.isoformat() if nearest else None,
            'next_upcoming_deadline':next_future.deadline.isoformat() if next_future else None}


def readiness_projection(scenario,result,as_of):
    deadlines=deadline_summary(scenario,as_of)
    cutoff=epoch(datetime.fromisoformat(as_of),scenario)
    upcoming_ids={o.order_id for o in scenario.orders if epoch(o.deadline,scenario)>=cutoff}
    upcoming=[r for r in result['orders'] if r['order_id'] in upcoming_ids]
    return {'complete':result['complete'],'orders':result['summary']['orders'],
            'units':result['summary']['units'],'base_late_orders':result['summary']['base_late_orders'],
            'expected_late_orders':result['summary']['expected_late_orders'],
            'shortage_units':result['summary']['shortage_units'],
            'extra_workers':result['summary']['extra_workers'],'workers':scenario.team.workers,
            'upcoming_base_late_orders':sum(bool(r['base_late']) for r in upcoming) if result['complete'] else None,
            'unconfirmed_stock':any(p.stock_source!='confirmed' for p in scenario.products),
            'stock_basis':'assumed' if scenario.assumptions else 'unknown',
            **deadlines}
