import os, secrets, hashlib, hmac, csv, io, json, math, time, ipaddress, re
from collections import OrderedDict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Optional
from uuid import uuid4
from urllib.parse import urlsplit
from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from pydantic import BaseModel, EmailStr, Field
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine, String, Text, DateTime, Boolean, Integer, ForeignKey, JSON, select, func, delete, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from .ghost_terminal_launcher import launch_local_ghost_terminal

APP_ENV=os.getenv('APP_ENV','development').strip().lower()
if APP_ENV not in {'development','test','production'}: raise RuntimeError('APP_ENV must be development, test, or production.')
DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./itclub.db')
if DATABASE_URL.startswith('postgres://'): DATABASE_URL=DATABASE_URL.replace('postgres://','postgresql+psycopg://',1)
if DATABASE_URL.startswith('postgresql://'): DATABASE_URL=DATABASE_URL.replace('postgresql://','postgresql+psycopg://',1)
SECRET=os.getenv('APP_SECRET','').strip()
ADMIN_USER=os.getenv('ADMIN_USERNAME','admin')
ADMIN_PASSWORD=os.getenv('ADMIN_PASSWORD','')
REDIS_URL=os.getenv('REDIS_URL','').strip()
FORWARDED_ALLOW_IPS=os.getenv('FORWARDED_ALLOW_IPS','').strip()
if not SECRET or len(SECRET)<32: raise RuntimeError('Set APP_SECRET to a random value of at least 32 characters.')
if not ADMIN_PASSWORD or len(ADMIN_PASSWORD)<14: raise RuntimeError('Set ADMIN_PASSWORD to a unique password of at least 14 characters.')
COOKIE_SECURE=os.getenv('COOKIE_SECURE','false').strip().lower()=='true'
cors_origins=[origin.strip().rstrip('/') for origin in os.getenv('CORS_ORIGINS','http://localhost:8080,http://127.0.0.1:8080,http://localhost:3000,http://127.0.0.1:3000').split(',') if origin.strip()]
if '*' in cors_origins: raise RuntimeError('CORS_ORIGINS cannot contain a wildcard when credentialed requests are enabled.')

def validate_production_config():
    if APP_ENV!='production': return
    if not COOKIE_SECURE: raise RuntimeError('Production requires COOKIE_SECURE=true.')
    if not DATABASE_URL.startswith('postgresql+psycopg://'): raise RuntimeError('Production requires a PostgreSQL DATABASE_URL using the psycopg driver.')
    if any(marker in DATABASE_URL.lower() for marker in ('replace','change-me','your-')):
        raise RuntimeError('Replace the placeholder DATABASE_URL before production startup.')
    if not ADMIN_USER or ADMIN_USER.lower()=='admin' or ADMIN_USER.lower().startswith(('replace','change-me','your-')):
        raise RuntimeError('Production requires a unique ADMIN_USERNAME; the default admin account is not allowed.')
    if SECRET.lower().startswith(('replace','change-me','your-')) or ADMIN_PASSWORD.lower().startswith(('replace','change-me','your-')):
        raise RuntimeError('Replace all placeholder secret and password values before production startup.')
    if not cors_origins: raise RuntimeError('Production requires at least one HTTPS CORS_ORIGINS entry.')
    for origin in cors_origins:
        try:
            parsed=urlsplit(origin)
            hostname=parsed.hostname
            parsed.port
        except ValueError:
            raise RuntimeError('Production CORS_ORIGINS entries must be valid HTTPS origins.')
        if parsed.scheme!='https' or not parsed.netloc or not hostname or parsed.path not in ('','/') or parsed.query or parsed.fragment or parsed.username or parsed.password:
            raise RuntimeError('Production CORS_ORIGINS entries must be HTTPS origins without paths or credentials.')
        hostname=hostname.lower().rstrip('.')
        if hostname=='localhost' or hostname.startswith(('replace','change-me','your-')) or hostname.endswith(('.localhost','.local','.test','.invalid','.example','.example.com','.example.net','.example.org')) or hostname in {'example.com','example.net','example.org'}:
            raise RuntimeError('Production CORS_ORIGINS cannot use local or reserved hostnames.')
        try:
            address=ipaddress.ip_address(hostname)
        except ValueError:
            address=None
        if address is not None and not address.is_global:
            raise RuntimeError('Production CORS_ORIGINS cannot use private or reserved IP addresses.')
        if address is None and (len(hostname)>253 or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',label) for label in hostname.split('.'))):
            raise RuntimeError('Production CORS_ORIGINS must use valid public DNS hostnames.')
    try:
        redis_url=urlsplit(REDIS_URL)
        redis_url.port
    except ValueError:
        raise RuntimeError('Production requires a valid authenticated TLS REDIS_URL.')
    if redis_url.scheme!='rediss' or not redis_url.hostname or not redis_url.password or redis_url.path not in ('','/0') or redis_url.query or redis_url.fragment:
        raise RuntimeError('Production requires an authenticated TLS REDIS_URL using the default Redis database.')
    if any(marker in REDIS_URL.lower() for marker in ('replace','change-me','your-')):
        raise RuntimeError('Replace the placeholder REDIS_URL before production startup.')
    if not FORWARDED_ALLOW_IPS or FORWARDED_ALLOW_IPS=='*':
        raise RuntimeError('Production requires FORWARDED_ALLOW_IPS with explicit trusted proxy IPs or CIDRs.')
    for proxy in FORWARDED_ALLOW_IPS.split(','):
        try:
            network=ipaddress.ip_network(proxy.strip(),strict=False)
        except ValueError:
            raise RuntimeError('FORWARDED_ALLOW_IPS must contain only valid proxy IPs or CIDRs.')
        if network.prefixlen==0:
            raise RuntimeError('FORWARDED_ALLOW_IPS cannot trust every address.')

validate_production_config()
engine=create_engine(DATABASE_URL, connect_args={'check_same_thread':False} if DATABASE_URL.startswith('sqlite') else {}, pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
redis_client=Redis.from_url(REDIS_URL,socket_connect_timeout=2,socket_timeout=2,health_check_interval=30) if REDIS_URL else None
signer=URLSafeTimedSerializer(SECRET,salt='itclub-admin-session-v1')

class Base(DeclarativeBase): pass
class Record(Base):
    __tablename__='records'
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    public_id:Mapped[str]=mapped_column(String(40),unique=True,index=True,default=lambda:uuid4().hex[:12].upper())
    kind:Mapped[str]=mapped_column(String(32),index=True)
    status:Mapped[str]=mapped_column(String(32),default='new',index=True)
    name:Mapped[str]=mapped_column(String(160),default='')
    email:Mapped[str]=mapped_column(String(254),default='')
    payload:Mapped[dict]=mapped_column(JSON,default=dict)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class Audit(Base):
    __tablename__='audit_logs'
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    actor:Mapped[str]=mapped_column(String(120))
    action:Mapped[str]=mapped_column(String(80))
    resource:Mapped[str]=mapped_column(String(80))
    resource_id:Mapped[str]=mapped_column(String(80),default='')
    detail:Mapped[str]=mapped_column(Text,default='')
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class AdminSession(Base):
    __tablename__='admin_sessions'
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    token_hash:Mapped[str]=mapped_column(String(64),unique=True,index=True)
    expires_at:Mapped[datetime]=mapped_column(DateTime(timezone=True))
    revoked:Mapped[bool]=mapped_column(Boolean,default=False)

def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def audit(s,actor,action,resource,rid='',detail=''):
    s.add(Audit(actor=actor,action=action,resource=resource,resource_id=str(rid),detail=detail[:1000])); s.commit()
def password_hash(pw,salt): return hashlib.pbkdf2_hmac('sha256',pw.encode(),salt,310000).hex()
# Environment password is verified via PBKDF2 at process startup; never stored in the database.
_pw_salt=secrets.token_bytes(16); _pw_digest=password_hash(ADMIN_PASSWORD,_pw_salt)
def valid_admin_password(pw): return hmac.compare_digest(password_hash(pw,_pw_salt),_pw_digest)
def current_admin(request:Request,s:Session=Depends(db)):
    token=request.cookies.get('itclub_admin')
    if not token: raise HTTPException(401,'Authentication required')
    try: data=signer.loads(token,max_age=60*60*8)
    except (BadSignature,SignatureExpired): raise HTTPException(401,'Session expired')
    digest=hashlib.sha256(token.encode()).hexdigest()
    row=s.scalar(select(AdminSession).where(AdminSession.token_hash==digest,AdminSession.revoked==False))
    if not row or row.expires_at.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc): raise HTTPException(401,'Session expired')
    return data['user']

app=FastAPI(title='IT Club Management API',version='1.0.0',docs_url=None if APP_ENV=='production' else '/docs',redoc_url=None if APP_ENV=='production' else '/redoc',openapi_url=None if APP_ENV=='production' else '/openapi.json')
MAX_MEDIA_UPLOAD_BYTES=5*1024*1024
MAX_MEDIA_REQUEST_BYTES=MAX_MEDIA_UPLOAD_BYTES+64*1024
MAX_API_REQUEST_BYTES=64*1024
MAX_PUBLIC_FORM_REQUEST_BYTES=16*1024
MAX_LOGIN_REQUEST_BYTES=4*1024

class MediaRequestSizeLimitMiddleware:
    def __init__(self, app): self.app=app

    async def __call__(self, scope, receive, send):
        if scope['type']!='http' or scope['method']!='POST' or scope['path']!='/api/admin/media':
            await self.app(scope,receive,send)
            return

        content_lengths=[value for name,value in scope.get('headers',[]) if name.lower()==b'content-length']
        if len(content_lengths)>1 or (content_lengths and not re.fullmatch(rb'[0-9]+',content_lengths[0])):
            response=JSONResponse({'detail':'Invalid Content-Length'},status_code=400)
            await response(scope,receive,send)
            return
        if content_lengths:
            declared_length=content_lengths[0].lstrip(b'0') or b'0'
            maximum_length=str(MAX_MEDIA_REQUEST_BYTES).encode()
            if len(declared_length)>len(maximum_length) or (len(declared_length)==len(maximum_length) and declared_length>maximum_length):
                response=JSONResponse({'detail':'Maximum upload size is 5 MB'},status_code=413)
                await response(scope,receive,send)
                return

        bytes_received=0

        async def receive_with_limit():
            nonlocal bytes_received
            message=await receive()
            if message['type']=='http.request':
                bytes_received+=len(message.get('body',b''))
                if bytes_received>MAX_MEDIA_REQUEST_BYTES: raise MediaRequestTooLarge
            return message

        try: await self.app(scope,receive_with_limit,send)
        except MediaRequestTooLarge:
            response=JSONResponse({'detail':'Maximum upload size is 5 MB'},status_code=413)
            await response(scope,receive,send)


class MediaRequestTooLarge(Exception): pass

class ApiRequestTooLarge(Exception): pass

class ApiRequestSizeLimitMiddleware:
    def __init__(self, app): self.app=app

    async def __call__(self, scope, receive, send):
        if scope['type']!='http' or scope['method'] not in {'POST','PATCH','PUT'} or not scope['path'].startswith('/api/') or scope['path']=='/api/admin/media':
            await self.app(scope,receive,send)
            return

        path=scope['path']
        limit=MAX_API_REQUEST_BYTES
        if path=='/api/auth/login': limit=MAX_LOGIN_REQUEST_BYTES
        elif path in {'/api/public/memberships','/api/public/registrations','/api/public/selection-check','/api/public/contacts'}:
            limit=MAX_PUBLIC_FORM_REQUEST_BYTES

        content_lengths=[value for name,value in scope.get('headers',[]) if name.lower()==b'content-length']
        if len(content_lengths)>1 or (content_lengths and not re.fullmatch(rb'[0-9]+',content_lengths[0])):
            response=JSONResponse({'detail':'Invalid Content-Length'},status_code=400)
            await response(scope,receive,send)
            return
        if content_lengths:
            declared_length=content_lengths[0].lstrip(b'0') or b'0'
            maximum_length=str(limit).encode()
            if len(declared_length)>len(maximum_length) or (len(declared_length)==len(maximum_length) and declared_length>maximum_length):
                response=JSONResponse({'detail':'Request body exceeds the allowed size'},status_code=413)
                await response(scope,receive,send)
                return

        bytes_received=0

        async def receive_with_limit():
            nonlocal bytes_received
            message=await receive()
            if message['type']=='http.request':
                bytes_received+=len(message.get('body',b''))
                if bytes_received>limit: raise ApiRequestTooLarge
            return message

        try: await self.app(scope,receive_with_limit,send)
        except ApiRequestTooLarge:
            response=JSONResponse({'detail':'Request body exceeds the allowed size'},status_code=413)
            await response(scope,receive,send)


app.add_middleware(MediaRequestSizeLimitMiddleware)
app.add_middleware(ApiRequestSizeLimitMiddleware)
app.add_middleware(CORSMiddleware,allow_origins=cors_origins,allow_credentials=True,allow_methods=['GET','POST','PATCH','DELETE'],allow_headers=['Content-Type','X-CSRF-Token'])

class RateLimiter:
    def __init__(self,redis_backend=None):
        self.redis_backend=redis_backend
        self._requests=OrderedDict()
        self._lock=Lock()
    def retry_after(self,key,limit,window_seconds):
        if self.redis_backend is not None:
            address,scope=key
            address_hash=hashlib.sha256(address.encode()).hexdigest()
            redis_key=f'itclub:rate:{scope}:{address_hash}'
            retry=self.redis_backend.eval(_REDIS_RATE_LIMIT_SCRIPT,1,redis_key,int(window_seconds*1000),limit,uuid4().hex)
            return int(retry) or None
        now=time.monotonic()
        with self._lock:
            timestamps=self._requests.get(key)
            if timestamps is None:
                if len(self._requests)>=10000: self._requests.popitem(last=False)
                timestamps=deque(); self._requests[key]=timestamps
            else: self._requests.move_to_end(key)
            while timestamps and now-timestamps[0]>=window_seconds: timestamps.popleft()
            if len(timestamps)>=limit: return max(1,math.ceil(window_seconds-(now-timestamps[0])))
            timestamps.append(now)
            return None

_REDIS_RATE_LIMIT_SCRIPT="""
local now = redis.call('TIME')
local now_ms = tonumber(now[1]) * 1000 + math.floor(tonumber(now[2]) / 1000)
local window_ms = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now_ms - window_ms)
if redis.call('ZCARD', KEYS[1]) >= limit then
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    return math.max(1, math.ceil((tonumber(oldest[2]) + window_ms - now_ms) / 1000))
end
redis.call('ZADD', KEYS[1], now_ms, ARGV[3])
redis.call('PEXPIRE', KEYS[1], window_ms)
return 0
"""

rate_limiter=RateLimiter(redis_client)
def rate_limit_dependency(scope,limit,window_seconds):
    def enforce(request:Request):
        address=request.client.host if request.client else 'unknown'
        try:
            retry=rate_limiter.retry_after((address,scope),limit,window_seconds)
        except RedisError:
            raise HTTPException(503,'Rate limiting is temporarily unavailable.')
        if retry is not None: raise HTTPException(429,'Too many requests. Please try again later.',headers={'Retry-After':str(retry)})
    return Depends(enforce)

login_rate_limit=rate_limit_dependency('admin-login',8,900)
public_form_rate_limit=rate_limit_dependency('public-form',12,60)
selection_check_rate_limit=rate_limit_dependency('selection-check',10,60)

class Login(BaseModel): username:str=Field(min_length=1,max_length=80); password:str=Field(min_length=1,max_length=256)
class Submission(BaseModel):
    name:str=Field(min_length=2,max_length=160); email:EmailStr; data:dict=Field(default_factory=dict)
class SelectionCheck(BaseModel):
    name:str=Field(min_length=1,max_length=160)
    student_class:str=Field(alias='class',min_length=1,max_length=80)
    section:str=Field(min_length=1,max_length=80)
class UpdateRecord(BaseModel): status:Optional[str]=Field(default=None,max_length=32); data:Optional[dict]=None
class ContentInput(BaseModel): title:str=Field(min_length=1,max_length=160); data:dict=Field(default_factory=dict)

@app.get('/api/health')
def health(s:Session=Depends(db)):
    try: s.execute(select(1))
    except SQLAlchemyError: raise HTTPException(503,'Service temporarily unavailable')
    if redis_client is not None:
        try: redis_client.ping()
        except RedisError: raise HTTPException(503,'Service temporarily unavailable')
    return {'status':'ok','service':'it-club-api'}

@app.get('/')
def api_root():
    return {
        'service':app.title,
        'message':'The public website is served separately from this API.',
        'health':'/api/health',
        'documentation':app.docs_url,
    }

@app.post('/api/local/ghost-terminal')
def start_local_ghost_terminal(request:Request):
    return launch_local_ghost_terminal(request,APP_ENV,cors_origins)

@app.post('/api/auth/login',dependencies=[login_rate_limit])
def login(body:Login,response:Response,s:Session=Depends(db)):
    if not hmac.compare_digest(body.username,ADMIN_USER) or not valid_admin_password(body.password): raise HTTPException(401,'Invalid username or password')
    now=datetime.now(timezone.utc)
    s.execute(delete(AdminSession).where(or_(AdminSession.revoked.is_(True),AdminSession.expires_at<=now)))
    token=signer.dumps({'user':ADMIN_USER,'nonce':secrets.token_urlsafe(16)})
    s.add(AdminSession(token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=now+timedelta(hours=8))); s.commit()
    response.set_cookie('itclub_admin',token,httponly=True,secure=COOKIE_SECURE,samesite='strict',max_age=28800,path='/')
    response.set_cookie('itclub_csrf',secrets.token_urlsafe(24),httponly=False,secure=COOKIE_SECURE,samesite='strict',max_age=28800,path='/')
    audit(s,ADMIN_USER,'login','session'); return {'authenticated':True,'username':ADMIN_USER}
@app.post('/api/auth/logout')
def logout(request:Request,response:Response,user:str=Depends(current_admin),s:Session=Depends(db)):
    csrf(request)
    token=request.cookies.get('itclub_admin'); row=s.scalar(select(AdminSession).where(AdminSession.token_hash==hashlib.sha256(token.encode()).hexdigest()))
    if row: row.revoked=True; s.commit()
    response.delete_cookie('itclub_admin',path='/'); response.delete_cookie('itclub_csrf',path='/'); audit(s,user,'logout','session'); return {'ok':True}
@app.get('/api/auth/me')
def me(user:str=Depends(current_admin)): return {'username':user,'authenticated':True}
def csrf(request:Request):
    cookie=request.cookies.get('itclub_csrf'); header=request.headers.get('X-CSRF-Token')
    if not cookie or not header or not hmac.compare_digest(cookie,header): raise HTTPException(403,'CSRF validation failed')
    origin=request.headers.get('origin')
    if not origin or origin not in cors_origins: raise HTTPException(403,'Request origin validation failed')
def clean_payload(data):
    try: serialized=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    except (TypeError,ValueError,RecursionError): raise HTTPException(422,'Submission must contain valid JSON data')
    if len(serialized)>12000: raise HTTPException(413,'Submission too large')
    return data

def create_public(kind,body,s):
    data=clean_payload(body.data)
    # Apply conservative text bounds before persistence.
    for k,v in data.items():
        if isinstance(v,str) and len(v)>5000: raise HTTPException(422,f'{k} is too long')
    rec=Record(kind=kind,name=body.name.strip(),email=str(body.email).lower(),payload=data,status='new')
    s.add(rec); s.commit(); s.refresh(rec)
    return {'id':rec.public_id,'status':rec.status,'message':'Received successfully. Keep your reference ID.'}
def validate_academic_details(data):
    for key in ('class','section','stream'):
        value=data.get(key)
        if not isinstance(value,str) or not value.strip():
            raise HTTPException(422,f'{key.title()} is required')
        if len(value.strip())>80:
            raise HTTPException(422,f'{key.title()} is too long')
    if data['stream'] not in {'Science','Management','Law','Humanities'}:
        raise HTTPException(422,'Stream must be Science, Management, Law, or Humanities')

@app.post('/api/public/memberships',dependencies=[public_form_rate_limit])
def membership(body:Submission,s:Session=Depends(db)):
    validate_academic_details(body.data)
    return create_public('membership',body,s)

@app.post('/api/public/selection-check',dependencies=[selection_check_rate_limit])
def selection_check(body:SelectionCheck,s:Session=Depends(db)):
    name=body.name.strip().lower()
    student_class=body.student_class.strip().lower()
    section=body.section.strip().lower()
    if not name or not student_class or not section:
        raise HTTPException(422,'Please enter your name, class, and section.')
    record=s.scalar(
        select(Record)
        .where(
            Record.kind=='membership',
            func.lower(func.trim(Record.name))==name,
            func.lower(func.trim(Record.payload['class'].as_string()))==student_class,
            func.lower(func.trim(Record.payload['section'].as_string()))==section,
        )
        .order_by(Record.created_at.desc(),Record.id.desc())
        .limit(1)
    )
    if not record:
        return {'result':'not_found','message':'No matching student record was found. Please check your details or contact the IT Club team.'}
    if record.status in {'approved','selected'}:
        return {'result':'selected','message':'You are selected for the IT Club. Congratulations!'}
    if record.status in {'rejected','not_selected'}:
        return {'result':'not_selected','message':'You are not selected for the IT Club at this time.'}
    return {'result':'pending','message':'Your selection result has not been published yet. Please check back later.'}

@app.post('/api/public/registrations',dependencies=[public_form_rate_limit])
def registration(body:Submission,s:Session=Depends(db)):
    validate_academic_details(body.data)
    event=str(body.data.get('event','')).strip()
    if not event: raise HTTPException(422,'Event is required')
    duplicate=s.scalar(select(Record).where(Record.kind=='registration',Record.email==str(body.email).lower(),Record.payload['event'].as_string()==event))
    if duplicate: raise HTTPException(409,'This email is already registered for this event')
    return create_public('registration',body,s)
@app.post('/api/public/contacts',dependencies=[public_form_rate_limit])
def contact(body:Submission,s:Session=Depends(db)): return create_public('contact',body,s)
@app.get('/api/public/content/{slug}')
def public_content(slug:str,s:Session=Depends(db)):
    r=s.scalar(select(Record).where(Record.kind=='content',Record.payload['slug'].as_string()==slug,Record.status=='published'))
    if not r: raise HTTPException(404,'Content not found')
    payload=r.payload if isinstance(r.payload,dict) else {}
    limits={'title':160,'summary':2000,'description':2000,'announcement':2000,'message':2000}
    return {key:value[:limit] for key,limit in limits.items() if isinstance((value:=payload.get(key)),str)}

@app.get('/api/public/events')
def public_events(limit:int=Query(default=12,ge=1,le=50),s:Session=Depends(db)):
    rows=s.scalars(select(Record).where(Record.kind=='event',Record.status.in_(['published','completed'])).order_by(Record.created_at.desc()).limit(limit)).all()
    events=[]
    for r in rows:
        data=r.payload if isinstance(r.payload,dict) else {}
        description=data.get('description') or data.get('summary')
        events.append({'id':r.public_id,'title':r.name,'description':description[:1000] if isinstance(description,str) else '',
                       'date':data.get('date','')[:80] if isinstance(data.get('date'),str) else '',
                       'location':data.get('location','')[:120] if isinstance(data.get('location'),str) else '',
                       'status':r.status,'registration_open':data.get('registration_open') is not False})
    return events

MANAGED_RECORD_KINDS=('membership','registration','contact','event','project','team','content')

@app.get('/api/admin/overview')
def overview(user:str=Depends(current_admin),s:Session=Depends(db)):
    counts={k:s.scalar(select(func.count()).select_from(Record).where(Record.kind==k)) or 0 for k in MANAGED_RECORD_KINDS}
    latest=s.scalars(select(Record).where(Record.kind.in_(MANAGED_RECORD_KINDS)).order_by(Record.created_at.desc()).limit(8)).all()
    return {'counts':counts,'recent':[serialize(r) for r in latest]}
def serialize(r): return {'id':r.id,'reference':r.public_id,'kind':r.kind,'status':r.status,'name':r.name,'email':r.email,'data':r.payload,'created_at':r.created_at.isoformat()}
@app.get('/api/admin/records/{kind}')
def list_records(kind:str,user:str=Depends(current_admin),s:Session=Depends(db)):
    if kind not in MANAGED_RECORD_KINDS: raise HTTPException(404,'Unknown resource')
    return [serialize(r) for r in s.scalars(select(Record).where(Record.kind==kind).order_by(Record.created_at.desc()).limit(500)).all()]
@app.post('/api/admin/records/{kind}')
def add_record(kind:str,body:ContentInput,request:Request,user:str=Depends(current_admin),s:Session=Depends(db)):
    csrf(request)
    if kind not in {'event','project','team','content'}: raise HTTPException(403,'This resource cannot be created here')
    status='published' if kind!='content' else 'draft'
    r=Record(kind=kind,name=body.title,payload=clean_payload(body.data),status=status); s.add(r); s.commit(); s.refresh(r); audit(s,user,'create',kind,r.public_id); return serialize(r)
@app.patch('/api/admin/records/{record_id}')
def update_record(record_id:int,body:UpdateRecord,request:Request,user:str=Depends(current_admin),s:Session=Depends(db)):
    csrf(request); r=s.get(Record,record_id)
    if not r: raise HTTPException(404,'Record not found')
    if body.status is not None:
        if body.status not in {'new','reviewing','approved','rejected','read','replied','published','draft','cancelled','completed'}: raise HTTPException(422,'Invalid status')
        r.status=body.status
    if body.data is not None: r.payload=clean_payload(body.data)
    r.updated_at=datetime.now(timezone.utc); s.commit(); audit(s,user,'update',r.kind,r.public_id); return serialize(r)
@app.delete('/api/admin/records/{record_id}')
def delete_record(record_id:int,request:Request,user:str=Depends(current_admin),s:Session=Depends(db)):
    csrf(request); r=s.get(Record,record_id)
    if not r: raise HTTPException(404,'Record not found')
    kind,rid=r.kind,r.public_id; s.delete(r); s.commit(); audit(s,user,'delete',kind,rid); return {'deleted':True}
@app.get('/api/admin/audit')
def audit_logs(user:str=Depends(current_admin),s:Session=Depends(db)):
    return [{'id':a.id,'actor':a.actor,'action':a.action,'resource':a.resource,'reference':a.resource_id,'detail':a.detail,'created_at':a.created_at.isoformat()} for a in s.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(300)).all()]
@app.get('/api/admin/export/{kind}')
def export(kind:str,user:str=Depends(current_admin),s:Session=Depends(db)):
    if kind not in MANAGED_RECORD_KINDS: raise HTTPException(404,'Unknown resource')
    rows=s.scalars(select(Record).where(Record.kind==kind).order_by(Record.created_at.desc())).all(); out=io.StringIO(); w=csv.writer(out); w.writerow(['reference','kind','status','name','email','created_at','data'])
    for r in rows: w.writerow([csv_safe(value) for value in [r.public_id,r.kind,r.status,r.name,r.email,r.created_at.isoformat(),str(r.payload)]])
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={kind}.csv'})

def csv_safe(value):
    text=str(value)
    if text.lstrip(' ').startswith(('=','+','-','@','\t','\r','\n')): return "'"+text
    return text

def matches_image_signature(content_type,data):
    if content_type=='image/png': return data.startswith(b'\x89PNG\r\n\x1a\n')
    if content_type=='image/jpeg': return data.startswith(b'\xff\xd8\xff')
    if content_type=='image/webp': return data.startswith(b'RIFF') and data[8:12]==b'WEBP'
    return False

def media_root(): return os.path.realpath(os.getenv('MEDIA_DIR','./media'))

@app.get('/api/admin/media/{filename}')
def download_media(filename:str,user:str=Depends(current_admin),s:Session=Depends(db)):
    media_types={'png':'image/png','jpg':'image/jpeg','webp':'image/webp'}
    match=re.fullmatch(r'([0-9a-f]{32})\.(png|jpg|webp)',filename)
    if not match: raise HTTPException(404,'Media not found')
    root=media_root(); path=os.path.realpath(os.path.join(root,filename))
    if os.path.dirname(path)!=root or not os.path.isfile(path): raise HTTPException(404,'Media not found')
    audit(s,user,'download','media',filename)
    return FileResponse(path,media_type=media_types[match.group(2)],filename=filename,
                        headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

@app.post('/api/admin/media')
def upload_media(request:Request,file:UploadFile=File(...),user:str=Depends(current_admin),s:Session=Depends(db)):
    csrf(request); allowed={'image/png':'png','image/jpeg':'jpg','image/webp':'webp'}
    if file.content_type not in allowed: raise HTTPException(415,'Only PNG, JPEG and WebP images are allowed')
    data=file.file.read(MAX_MEDIA_UPLOAD_BYTES+1)
    if len(data)>MAX_MEDIA_UPLOAD_BYTES: raise HTTPException(413,'Maximum upload size is 5 MB')
    if not matches_image_signature(file.content_type,data): raise HTTPException(415,'Uploaded file content does not match its image type')
    # Store files outside executable source tree; configure MEDIA_DIR to a persistent private volume.
    root=media_root(); os.makedirs(root,mode=0o750,exist_ok=True); name=uuid4().hex+'.'+allowed[file.content_type]
    path=os.path.join(root,name)
    with open(path,'xb') as f: f.write(data)
    audit(s,user,'upload','media',name); return {'filename':name,'stored':True,'note':'Serve uploads through an authenticated/static media service; do not execute uploaded files.'}

@app.middleware('http')
async def security_headers(request:Request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
    if request.url.path in {'/api/admin','/api/public/selection-check'} or request.url.path.startswith(('/api/admin/','/api/auth/')):
        response.headers['Cache-Control']='private, no-store'
    if APP_ENV=='production': response.headers['Strict-Transport-Security']='max-age=31536000'
    return response
