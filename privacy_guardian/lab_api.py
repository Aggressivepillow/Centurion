"""Loopback-only single-subject synthetic API factory. No production data or actions."""
import hashlib
import hmac
import re
import secrets
import threading
import time
import uuid
from collections import deque
from fastapi import FastAPI,Request,HTTPException
from fastapi.responses import JSONResponse,HTMLResponse,Response
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel,ConfigDict,StrictInt,StrictStr
from .postgres_subjects import payload

TOKEN_RE=re.compile(r'[A-Za-z0-9_-]{43}')
MAX_BODY=8192

class Sessions:
    def __init__(self,bootstrap,*,clock=time.monotonic,single_use=False,totp=None):
        if not isinstance(bootstrap,str) or not TOKEN_RE.fullmatch(bootstrap):raise ValueError('Random 32-byte bootstrap token required')
        self.bootstrap=hashlib.sha256(bootstrap.encode()).digest()
        self.clock=clock;self.lock=threading.Lock();self.sessions={};self.attempts=deque()
        self.single_use=single_use;self.used=False;self.totp=totp
    def issue(self,secret,otp=None):
        with self.lock:
            now=self.clock()
            while self.attempts and self.attempts[0]<=now-60:self.attempts.popleft()
            if len(self.attempts)>=10:raise HTTPException(429,'Session issuance rate limited')
            self.attempts.append(now)
            if self.single_use and self.used:raise HTTPException(401,'Bootstrap already consumed; restart locally')
            if not isinstance(secret,str) or not TOKEN_RE.fullmatch(secret) or not hmac.compare_digest(hashlib.sha256(secret.encode()).digest(),self.bootstrap):
                raise HTTPException(401,'Unauthorized')
            self.sessions={k:v for k,v in self.sessions.items() if v>now}
            if len(self.sessions)>=8:raise HTTPException(429,'Session capacity reached')
            if self.totp is not None and not self.totp.consume(otp):raise HTTPException(401,'Unauthorized')
            token=secrets.token_urlsafe(32)
            self.sessions[hashlib.sha256(token.encode()).digest()]=now+900
            self.used=True
            return token
    def digest(self,header):
        if not isinstance(header,str) or not header.startswith('Bearer ') or not TOKEN_RE.fullmatch(header[7:]):
            raise HTTPException(401,'Unauthorized')
        return hashlib.sha256(header[7:].encode()).digest()
    def require(self,header):
        d=self.digest(header)
        with self.lock:
            if self.sessions.get(d,0)<=self.clock():
                self.sessions.pop(d,None)
                raise HTTPException(401,'Session expired or invalid')
        return d
    def revoke(self,header):
        d=self.require(header)
        with self.lock:self.sessions.pop(d,None)

class Fixture(BaseModel):
    model_config=ConfigDict(extra='forbid')
    label:StrictStr
    state:StrictStr
class Change(Fixture):
    revision:StrictInt

def create_app(store,bootstrap,*,synthetic_confirmed=False,clock=time.monotonic,audit=None,single_use=False,totp=None,scheme='http'):
    if synthetic_confirmed is not True or store.expected_subject is None:
        raise ValueError('Explicit synthetic confirmation and bound subject required')
    if scheme not in ('http','https'):raise ValueError('Invalid local transport scheme')
    if totp is not None and scheme!='https':raise ValueError('Authenticator verification requires local TLS')
    sessions=Sessions(bootstrap,clock=clock,single_use=single_use,totp=totp)
    from .lab_dashboard import HTML,CSS,JS
    app=FastAPI(title='Privacy Guardian synthetic subject API',docs_url=None,redoc_url=None,openapi_url=None)
    app.state.sessions=sessions
    @app.middleware('http')
    async def boundary(request,call_next):
        # Host and peer check also limits DNS rebinding. Do not enable proxy-header trust.
        host=request.headers.get('host','')
        peer=request.client.host if request.client else ''
        if host not in ('127.0.0.1:8766','localhost:8766') or peer not in ('127.0.0.1','::1') or request.url.scheme!=scheme:
            response=JSONResponse({'detail':'Loopback only'},status_code=403)
        elif request.headers.get('origin') not in (None,scheme+'://'+host) or request.headers.get('cookie') is not None or request.headers.get('sec-fetch-site') not in (None,'none','same-origin'):
            response=JSONResponse({'detail':'Cross-origin or cookie requests not supported'},status_code=403)
        elif request.method in ('POST','PUT'):
            # Require a bounded declared length, reject transfer encoding. ASGI server
            # limits and proxy configuration remain necessary outside this lab.
            length=request.headers.get('content-length','')
            if request.headers.get('transfer-encoding') or not length.isascii() or not length.isdigit() or len(length)>5 or int(length)>MAX_BODY:
                response=JSONResponse({'detail':'Invalid request size'},status_code=413)
            else:response=await dispatch(request,call_next)
        else:response=await dispatch(request,call_next)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Content-Security-Policy']="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"
        response.headers['Cross-Origin-Resource-Policy']='same-origin'
        response.headers['Referrer-Policy']='no-referrer'
        return response
    async def dispatch(request,call_next):
        path=request.url.path
        if audit is None or path in ('/','/dashboard.js','/dashboard.css'):
            return await call_next(request)
        route='session' if path=='/session' else 'records' if path=='/records' else 'record' if path.startswith('/records/') else 'unknown'
        method=request.method if request.method in ('GET','POST','PUT','DELETE') else 'OTHER'
        i=uuid.uuid4()
        from starlette.concurrency import run_in_threadpool
        try:await run_in_threadpool(audit.event,i,method,route,'attempt')
        except Exception:return JSONResponse({'detail':'Audit unavailable; operation not started'},status_code=503)
        try:response=await call_next(request)
        except Exception:response=JSONResponse({'detail':'Operation unavailable'},status_code=503)
        try:await run_in_threadpool(audit.event,i,method,route,'outcome',response.status_code)
        except Exception:return JSONResponse({'detail':'Audit outcome unavailable; reconcile before retry'},status_code=503)
        return response
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({'detail':'Invalid request'},status_code=422)
    @app.get('/',response_class=HTMLResponse)
    def dashboard():return HTMLResponse(HTML.replace('<!-- MFA -->','<label for="otp">Authenticator code</label><input id="otp" type="password" inputmode="numeric" autocomplete="off" pattern="[0-9]{6}" maxlength="6" required>' if totp is not None else ''))
    @app.get('/dashboard.js')
    def javascript():return Response(JS,media_type='text/javascript')
    @app.get('/dashboard.css')
    def stylesheet():return Response(CSS,media_type='text/css')
    @app.exception_handler(Exception)
    async def failure(request,exc):
        return JSONResponse({'detail':'Operation unavailable'},status_code=503,headers={'Cache-Control':'no-store'})
    def auth(request):
        sessions.require(request.headers.get('authorization'))
    @app.post('/session')
    def login(request:Request):
        header=request.headers.get('authorization','')
        token=sessions.issue(header[7:] if header.startswith('Bearer ') else '',request.headers.get('x-pg-otp'))
        return {'access_token':token,'token_type':'Bearer','expires_in':900,'mode':'synthetic_only'}
    @app.delete('/session')
    def logout(request:Request):
        sessions.revoke(request.headers.get('authorization'))
        return {'revoked':True}
    @app.get('/records')
    def records(request:Request):
        auth(request)
        return {'mode':'synthetic_only','records':store.list(),'external_actions':0}
    @app.get('/records/{record_id}')
    def record(record_id:uuid.UUID,request:Request):
        auth(request)
        try:return store.get(record_id)
        except KeyError:raise HTTPException(404,'Record unavailable') from None
    @app.post('/records',status_code=201)
    def create(value:Fixture,request:Request):
        auth(request)
        try:
            data=value.model_dump();payload(data)
            return {'id':store.create(data),'revision':1}
        except ValueError:raise HTTPException(400,'Record rejected') from None
    @app.put('/records/{record_id}')
    def update(record_id:uuid.UUID,value:Change,request:Request):
        auth(request)
        try:
            data=value.model_dump();revision=data.pop('revision');payload(data)
            return {'revision':store.update(record_id,revision,data)}
        except ValueError:raise HTTPException(409,'Record unavailable or changed') from None
    from .lab_body_guard import BodyGuard
    app.add_middleware(BodyGuard,limit=MAX_BODY)
    return app
