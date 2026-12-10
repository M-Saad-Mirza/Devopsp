"""HTTP application. Start with one worker: uvicorn app.main:app --host 127.0.0.1 --port 8000."""
from contextlib import asynccontextmanager
from pathlib import Path
import logging
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError
from starlette.types import ASGIApp, Receive, Scope, Send
from app import __version__, models as m
from app.config import get_settings
from app.database import engine, SessionLocal
from app.routers import accounts, projects, documents, meetings, knowledge, overview
from app.services.ai import get_ai

logger=logging.getLogger(__name__)
settings=get_settings()


@asynccontextmanager
async def lifespan(app:FastAPI):
    settings.data_dir.mkdir(parents=True,exist_ok=True)
    try:
        # A killed local process cannot resume Whisper mid-file. Retain recording and permit retry.
        with SessionLocal() as db:
            db.execute(update(m.Meeting).where(m.Meeting.status=='processing').values(
                status='failed',error='Processing was interrupted by a server restart. Retry this recording.'))
            db.commit()
    except SQLAlchemyError:
        logger.warning('Database is not initialized or unavailable. Run python -m app.bootstrap after configuring .env.')
    yield
    engine.dispose()


class BodyLimitMiddleware:
    """Bound whole incoming requests, including chunked multipart bodies."""
    def __init__(self,app:ASGIApp,limit=110*1024*1024):self.app,self.limit=app,limit
    async def __call__(self,scope:Scope,receive:Receive,send:Send):
        if scope['type']!='http':return await self.app(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        try:length=int(headers.get(b'content-length',b'0'))
        except ValueError:
            return await JSONResponse({'detail':'Invalid Content-Length header.'},status_code=400)(scope,receive,send)
        if length>self.limit:
            return await JSONResponse({'detail':'Request exceeds the 110 MB limit.'},status_code=413)(scope,receive,send)
        size=0
        async def limited_receive():
            nonlocal size
            message=await receive()
            if message['type']=='http.request':
                size+=len(message.get('body',b''))
                if size>self.limit:raise HTTPException(413,'Request exceeds the 110 MB limit.')
            return message
        await self.app(scope,limited_receive,send)


app=FastAPI(title='Handover AI - Version 2',version=__version__,lifespan=lifespan,

            description='Local project knowledge, approved document changes, meetings and handover summaries.')
app.add_middleware(BodyLimitMiddleware)
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in settings.cors_origins.split(',') if x.strip()],
                   allow_credentials=False,allow_methods=['GET','POST','PATCH','DELETE','OPTIONS'],
                   allow_headers=['Authorization','Content-Type'])


@app.middleware('http')
async def security_headers(request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Frame-Options']='DENY'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control']='no-store'
    elif request.url.path not in ['/docs','/redoc']:
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    return response


@app.get('/api/health',tags=['System'])
def health():
    ready=True
    try:
        with SessionLocal() as db:db.execute(select(m.Company.id).limit(1))
    except SQLAlchemyError:ready=False
    try:ai=get_ai().health()
    except Exception:ai={'ollama':'unavailable','model':'unavailable','embeddings':'unavailable','whisper':'unavailable'}
    return JSONResponse({'status':'ok' if ready else 'degraded','database':'ready' if ready else 'unavailable',
                         'ai':ai,'version':__version__},status_code=200 if ready else 503)


for router in (accounts.router,projects.router,documents.router,meetings.router,knowledge.router,overview.router):
    app.include_router(router,prefix='/api')

# Vite's hash routes work from an ordinary static index; API routes above always take priority.
frontend=Path(__file__).resolve().parents[2]/'frontend'/'dist'
if frontend.is_dir():
    app.mount('/',StaticFiles(directory=frontend,html=True),name='frontend')
else:
    @app.get('/')
    def root():return {'message':'Handover AI API is running. Build frontend/ or start the Vite development server.','docs':'/docs'}
