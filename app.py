"""Small Vercel entrypoint. Published Olist evidence comes from Supabase."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from api.operations import router,data,assumption_data,queue_projections
from api.repository import StorageUnavailable,repository,backend_name
from api.evidence_store import info as dataset_info

app=FastAPI(title='Olist Operations',version='1.1.0',docs_url=None,redoc_url=None,openapi_url=None)
app.include_router(router)


@app.exception_handler(StorageUnavailable)
async def storage_error(request,error):
    return JSONResponse(status_code=503,content={'detail':str(error)},headers={'Cache-Control':'no-store'})


@app.middleware('http')
async def response_headers(request,call_next):
    response=await call_next(request)
    response.headers['Cache-Control']='no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


@app.get('/api/health')
def health():
    snapshot=data()
    if not assumption_data() or not queue_projections():
        return JSONResponse(status_code=503,content={'detail':'ข้อมูล Operations ไม่ครบหรือลายเซ็นไม่ตรง ตรวจ Dataset ที่เผยแพร่และ domain source ก่อน deploy'})
    with repository() as repo:repo.check()
    metadata=dataset_info()
    return {'status':'ok','mode':'shared_demo','database':backend_name(),'as_of':snapshot['as_of'],
            'data_source':metadata['data_source'],'dataset_id':metadata['dataset_id']}
