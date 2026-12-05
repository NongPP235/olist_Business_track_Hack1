from functools import lru_cache
from contextlib import asynccontextmanager
from pathlib import Path
import csv
import io
import json
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.openapi.docs import get_swagger_ui_html
from pydantic import BaseModel, ConfigDict, Field
from .scenario import simulate, staffing
from .loss import router as loss_router
from .operations import router as operations_router
from .repository import StorageUnavailable
from ml.predict import score_seller, bundle

ROOT = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(application):
    # Load trusted local models before accepting requests, so a demo's first
    # seller opens as quickly as later sellers rather than importing ML on click.
    if (ROOT/'artifacts/model_bundle.joblib').exists():
        bundle()
    yield


app = FastAPI(title='Olist Operations', version='1.0.0', lifespan=lifespan, docs_url=None, redoc_url=None, description='Historical Black Friday 2017 prototype. Forecasts and assumptions are separated.')
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173','http://127.0.0.1:5173'], allow_methods=['GET','POST'], allow_headers=['Content-Type'])
app.include_router(loss_router)
app.include_router(operations_router)


@app.exception_handler(StorageUnavailable)
async def storage_error(request,error):
    return JSONResponse(status_code=503,content={'detail':str(error)},headers={'Cache-Control':'no-store'})


@app.middleware('http')
async def local_resources_only(request, call_next):
    response=await call_next(request)
    response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; connect-src 'self'; frame-src 'self'; object-src 'none'; base-uri 'self'"
    return response


docs_assets=ROOT/'frontend/dist/vendor/swagger'
if docs_assets.exists():
    app.mount('/docs-assets',StaticFiles(directory=docs_assets),name='docs-assets')


@app.get('/docs',include_in_schema=False)
def local_api_docs():
    return get_swagger_ui_html(openapi_url=app.openapi_url,title='Olist Operations API',
        swagger_js_url='/docs-assets/swagger-ui-bundle.js',swagger_css_url='/docs-assets/swagger-ui.css',
        swagger_favicon_url='/docs-assets/favicon-32x32.png',swagger_ui_parameters={'validatorUrl':None})


@lru_cache
def data():
    path = ROOT / 'artifacts/dashboard.json'
    if not path.exists():
        raise HTTPException(503, 'Training artifacts missing. Run python -m ml.train first.')
    return json.loads(path.read_text(encoding='utf-8'))


@app.get('/api/health')
def health():
    d = data()
    return {'status':'ok','trained_at':d['report']['trained_at'], 'mode':'historical_prototype'}


@app.get('/api/overview')
def overview():
    d = data()
    sellers = d['sellers']
    return {k:d[k] for k in ['report','model_card','manifest','validation_metrics','test_metrics','coverage','release_gate','trend']} | {
        'summary':{'seller_count':len(sellers), 'predicted_orders':sum(s['predicted_orders'] for s in sellers),
                   'predicted_units':sum(s['predicted_units'] for s in sellers),
                   'review_count':sum(s['closed_handoffs_56'] < 20 for s in sellers),
                   'top30_mean_risk':sum(s['risk_score'] for s in sellers[:30])/min(30,len(sellers))},
        'states':sorted({s['seller_state'] for s in sellers})}


@app.get('/api/sellers')
def sellers(q:str='', state:str='', min_risk:float=Query(0,ge=0,le=1),
            sort:Literal['priority_rank','predicted_orders','risk_score']='priority_rank',
            offset:int=Query(0,ge=0), limit:int=Query(20,ge=1,le=100)):
    rows = [s for s in data()['sellers'] if (not state or s['seller_state']==state)
            and s['risk_score']>=min_risk and (not q or q.casefold() in (s['seller_id']+' '+s['seller_city']).casefold())]
    rows.sort(key=lambda s:s[sort], reverse=sort!='priority_rank')
    return {'total':len(rows), 'offset':offset, 'limit':limit, 'items':rows[offset:offset+limit]}


@app.get('/api/sellers/{seller_id}')
def seller_detail(seller_id:str):
    seller = next((s for s in data()['sellers'] if s['seller_id']==seller_id), None)
    if not seller:
        raise HTTPException(404, 'Seller not found')
    return {'seller':seller, 'sku':[s for s in data()['sku'] if s['seller_id']==seller_id], 'prediction':score_seller(seller)}


class Scenario(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    top_n:int=Field(30,ge=1,le=100)
    reduction_days:float=Field(1,ge=0,le=2)
    passthrough:float=Field(.5,ge=0,le=1)
    service_cost:float=Field(8,ge=0,le=10000)
    events:int=Field(1,ge=1,le=12)
    other_cost:float=Field(200,ge=0,le=1e7)
    implementation_cost:float=Field(3000,ge=0,le=1e8)
    monthly_cost:float=Field(100,ge=0,le=1e7)
    packers_available:float=Field(1,ge=0,le=1000)
    minutes_per_unit:float=Field(5,gt=0,le=480)
    hours_per_day:float=Field(6,gt=0,le=24)
    utilization:float=Field(.75,gt=0,le=1)
    hourly_wage:float=Field(15,ge=0,le=10000)


@app.post('/api/simulate')
def simulation(settings:Scenario):
    return simulate(data(), settings)


class Plan(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
    seller_id:str
    stock_on_hand:float|None=Field(None,ge=0,le=1e9)
    inbound:float|None=Field(None,ge=0,le=1e9)
    reserved:float|None=Field(None,ge=0,le=1e9)
    packers:float=Field(1,ge=0,le=1000)
    minutes:float=Field(5,gt=0,le=480)
    hours:float=Field(6,gt=0,le=24)
    utilization:float=Field(.75,gt=0,le=1)
    wage:float=Field(15,ge=0,le=10000)


@app.post('/api/plan')
def plan(settings:Plan):
    s = seller_detail(settings.seller_id)['seller']
    complete = all(v is not None for v in [settings.stock_on_hand, settings.inbound, settings.reserved])
    available = max(0, settings.stock_on_hand+settings.inbound-settings.reserved) if complete else None
    return staffing(s['planning_upper_units'],settings.packers,settings.minutes,settings.hours,settings.utilization,settings.wage) | {
        'planning_units':s['planning_upper_units'], 'available_stock':available,
        'additional_stock_needed':max(0,s['planning_upper_units']-available) if complete else None,
        'source':'user_scenario_not_measured', 'scope':'seller_total_not_sku_replenishment'}


@app.get('/api/export/sellers.csv')
def export_sellers():
    fields=['priority_rank','seller_id','seller_city','seller_state','predicted_orders','predicted_units','planning_upper_units','risk_score','history_flag']
    buf=io.StringIO(); writer=csv.DictWriter(buf,fieldnames=fields,extrasaction='ignore'); writer.writeheader()
    # Neutralize spreadsheet formula prefixes in external string fields.
    for row in data()['sellers']:
        writer.writerow({k:("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@')) else v) for k,v in row.items() if k in fields})
    return Response('\ufeff'+buf.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="seller_readiness.csv"'})


dist=ROOT/'frontend/dist'
if dist.exists():
    app.mount('/assets',StaticFiles(directory=dist/'assets'),name='assets')
    @app.get('/', include_in_schema=False)
    def index():
        return FileResponse(dist/'index.html')
