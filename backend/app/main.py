import os, secrets, hashlib, hmac, csv, io, json, math, time, ipaddress, re, zlib
from collections import OrderedDict, deque
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
from threading import Lock
from typing import Optional, Literal
from dataclasses import dataclass
from uuid import uuid4
from urllib.parse import urlsplit
from fastapi import FastAPI, Depends, HTTPException, Query, Request, Response, UploadFile, File
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from pydantic import BaseModel, EmailStr, Field
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import create_engine, String, Text, DateTime, Boolean, Integer, ForeignKey, JSON, select, func, delete, or_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from .ghost_terminal_launcher import (
    launch_local_ghost_terminal,
    stop_local_ghost_terminal,
    validate_local_ghost_terminal_request,
)
from .ghost_terminal_session import create_ghost_terminal_router
from .security_headers import api_content_security_policy, legacy_content_security_policy, websocket_sources_for_origin

APP_ENV=os.getenv('APP_ENV','development').strip().lower()
if APP_ENV not in {'development','test','production'}: raise RuntimeError('APP_ENV must be development, test, or production.')
DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./itclub.db')
if DATABASE_URL.startswith('postgres://'): DATABASE_URL=DATABASE_URL.replace('postgres://','postgresql+psycopg://',1)
if DATABASE_URL.startswith('postgresql://'): DATABASE_URL=DATABASE_URL.replace('postgresql://','postgresql+psycopg://',1)
SECRET=os.getenv('APP_SECRET','').strip()
ADMIN_USER=os.getenv('ADMIN_USERNAME','').strip()
ADMIN_PASSWORD=os.getenv('ADMIN_PASSWORD','')
REDIS_URL=os.getenv('REDIS_URL','').strip()
FORWARDED_ALLOW_IPS=os.getenv('FORWARDED_ALLOW_IPS','').strip()
SITE_ROOT=Path(os.getenv('SITE_ROOT',Path(__file__).resolve().parents[2])).resolve()
PUBLIC_SITE_FILES={'code-runner.html','code-runner.js','community.html','events.html','footer.css','footer.js','ghost-terminal.js','index.html','join.html','programs.html','projects.html','results.html','script.js','styles.css','team.html'}
PUBLIC_SITE_DIRECTORIES={'admin','assets'}
PRIVATE_SITE_ROOTS={'backend','docs','frontend','node_modules','platform','.git'}
STATIC_ASSET_SUFFIXES={'.avif','.cjs','.css','.csv','.eot','.gif','.ico','.jpeg','.jpg','.js','.json','.mjs','.mp3','.mp4','.otf','.pdf','.png','.svg','.ttf','.txt','.wasm','.webm','.webmanifest','.webp','.woff','.woff2','.xml'}
if not SECRET or len(SECRET)<32: raise RuntimeError('Set APP_SECRET to a random value of at least 32 characters.')
if not ADMIN_PASSWORD or len(ADMIN_PASSWORD)<14: raise RuntimeError('Set ADMIN_PASSWORD to a unique password of at least 14 characters.')
if not ADMIN_USER: raise RuntimeError('Set ADMIN_USERNAME to the Super Admin sign-in ID.')
COOKIE_SECURE=os.getenv('COOKIE_SECURE','false').strip().lower()=='true'
cors_origins=[origin.strip().rstrip('/') for origin in os.getenv('CORS_ORIGINS','http://localhost:8080,http://127.0.0.1:8080,http://localhost:3000,http://127.0.0.1:3000').split(',') if origin.strip()]
if '*' in cors_origins: raise RuntimeError('CORS_ORIGINS cannot contain a wildcard when credentialed requests are enabled.')

def validate_production_config():
    if APP_ENV!='production': return
    if not re.fullmatch(r'[0-9a-fA-F]{64,}',SECRET) or len(set(SECRET.lower()))<12: raise RuntimeError('Production APP_SECRET must be 64+ diverse hexadecimal characters generated from at least 32 random bytes.')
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
signer=URLSafeTimedSerializer(SECRET,salt='itclub-admin-session-v1',signer_kwargs={'digest_method':hashlib.sha256,'key_derivation':'hmac'})

class Base(DeclarativeBase): pass
class Record(Base):
    __tablename__='records'
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    public_id:Mapped[str]=mapped_column(String(40),unique=True,index=True,default=lambda:secrets.token_hex(16).upper())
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
    account_id:Mapped[Optional[int]]=mapped_column(ForeignKey('rbac_accounts.id'),nullable=True,index=True)
class RbacAccount(Base):
    __tablename__='rbac_accounts'
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    username:Mapped[str]=mapped_column(String(80),unique=True,index=True)
    role:Mapped[str]=mapped_column(String(16),index=True)
    password_salt:Mapped[str]=mapped_column(String(32))
    password_digest:Mapped[str]=mapped_column(String(255))
    active:Mapped[bool]=mapped_column(Boolean,default=True,index=True)
    permissions:Mapped[list]=mapped_column(JSON,default=list)
    created_by:Mapped[str]=mapped_column(String(80))
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))
class MemberDraft(Base):
    __tablename__='member_drafts'
    id:Mapped[int]=mapped_column(Integer,primary_key=True)
    owner_id:Mapped[int]=mapped_column(ForeignKey('rbac_accounts.id'),index=True)
    title:Mapped[str]=mapped_column(String(160))
    payload:Mapped[dict]=mapped_column(JSON,default=dict)
    created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
    updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc),onupdate=lambda:datetime.now(timezone.utc))

def db():
    s=SessionLocal()
    try: yield s
    finally: s.close()
def audit(s,actor,action,resource,rid='',detail=''):
    s.add(Audit(actor=actor,action=action,resource=resource,resource_id=str(rid),detail=detail[:1000])); s.commit()
password_hasher=PasswordHasher(time_cost=3,memory_cost=65536,parallelism=2,hash_len=32,salt_len=16)
def password_hash(pw): return password_hasher.hash(pw)
def legacy_password_hash(pw,salt): return hashlib.pbkdf2_hmac('sha256',pw.encode(),salt,310000).hex()
# Environment-managed credentials are hashed once at startup and are never stored in the database.
_admin_password_digest=password_hash(ADMIN_PASSWORD)
_dummy_password_digest=password_hash(secrets.token_urlsafe(32))
def _verify_argon2(digest,pw):
    try: return password_hasher.verify(digest,pw)
    except (VerificationError,ValueError,TypeError): return False
def valid_admin_password(pw): return _verify_argon2(_admin_password_digest,pw)
def valid_account_password(pw,account):
    digest=account.password_digest
    if isinstance(digest,str) and digest.startswith('$argon2id$'):
        return _verify_argon2(digest,pw)
    try:
        salt=bytes.fromhex(account.password_salt)
        expected=digest.encode('ascii')
        return hmac.compare_digest(legacy_password_hash(pw,salt).encode('ascii'),expected)
    except (AttributeError,UnicodeEncodeError,ValueError,TypeError):
        return False

ADMIN_PERMISSION_OPTIONS=frozenset({
    'overview:read','content:read','content:create','content:update','content:publish','content:delete',
    'events:read','events:create','events:update','events:delete',
    'projects:read','projects:create','projects:update','projects:delete',
    'submissions:read','submissions:moderate','submissions:delete','media:read','media:upload',
})
ADMIN_DEFAULT_PERMISSIONS=frozenset({
    'overview:read','content:read','content:create','content:update',
    'events:read','events:create','events:update','projects:read','projects:create','projects:update',
    'submissions:read','submissions:moderate','media:read','media:upload',
})
MEMBER_PERMISSION_OPTIONS=frozenset({'workspace:read','drafts:read','drafts:create','drafts:update'})
MEMBER_DEFAULT_PERMISSIONS=frozenset({'workspace:read'})
SUPER_ADMIN_PERMISSION_OPTIONS=ADMIN_PERMISSION_OPTIONS|MEMBER_PERMISSION_OPTIONS|frozenset({'users:manage','roles:manage','security:manage','settings:manage','deployments:manage','team:manage','audit:read'})

@dataclass(frozen=True)
class Principal:
    username:str
    role:str
    permissions:frozenset[str]
    account_id:Optional[int]=None
    acting_as:Optional[dict]=None
    @property
    def is_super_admin(self): return self.role=='super_admin'

def allowed_permissions(role):
    if role=='admin': return ADMIN_PERMISSION_OPTIONS
    if role=='member': return MEMBER_PERMISSION_OPTIONS
    return frozenset()

def default_permissions(role):
    if role=='admin': return ADMIN_DEFAULT_PERMISSIONS
    if role=='member': return MEMBER_DEFAULT_PERMISSIONS
    return frozenset()

def normalized_permissions(role,values):
    if not isinstance(values,(list,tuple,set,frozenset)) or any(not isinstance(value,str) for value in values):
        raise HTTPException(422,'Permissions must be a list of supported permission keys.')
    selected=set(values)
    if len(selected)!=len(values) or not selected.issubset(allowed_permissions(role)):
        raise HTTPException(422,'One or more permissions are outside this role\'s allowed boundary.')
    if role=='member' and selected.intersection({'drafts:create','drafts:update'}) and 'drafts:read' not in selected:
        raise HTTPException(422,'Member draft creation and editing require drafts:read.')
    return sorted(selected)

def has_permission(principal,permission):
    return principal.is_super_admin or permission in principal.permissions

def require_permission(principal,permission):
    if not has_permission(principal,permission): raise HTTPException(403,'Permission denied')

def public_site_file(site_path):
    if site_path=='favicon.ico': site_path='assets/logo.png'
    if '\\' in site_path: return None
    relative=PurePosixPath(site_path)
    if relative.is_absolute() or any(part in {'','..','.'} for part in relative.parts): return None
    if any(part.startswith('.') for part in relative.parts): return None
    if relative.suffix.lower()=='.map': return None
    parts=relative.parts
    if len(parts)==1 and parts[0] in PUBLIC_SITE_FILES: pass
    elif parts and parts[0] in PUBLIC_SITE_DIRECTORIES: pass
    else: return None
    path=SITE_ROOT.joinpath(*parts).resolve()
    if not path.is_relative_to(SITE_ROOT): return None
    if path.is_dir(): path=path/'index.html'
    return path if path.is_file() else None

def current_admin(request:Request,s:Session=Depends(db)):
    token=request.cookies.get('itclub_admin')
    if not token: raise HTTPException(401,'Authentication required')
    try: data=signer.loads(token,max_age=60*60*8)
    except (BadSignature,SignatureExpired): raise HTTPException(401,'Session expired')
    digest=hashlib.sha256(token.encode()).hexdigest()
    row=s.scalar(select(AdminSession).where(AdminSession.token_hash==digest,AdminSession.revoked==False))
    if not row or row.expires_at.replace(tzinfo=timezone.utc)<datetime.now(timezone.utc): raise HTTPException(401,'Session expired')
    username=data.get('user')
    if not isinstance(username,str): raise HTTPException(401,'Session expired')
    if hmac.compare_digest(username.encode('utf-8'),ADMIN_USER.encode('utf-8')):
        if row.account_id is not None: raise HTTPException(401,'Session expired')
        acting_as=None
        acting_as_id=data.get('view_as_account_id')
        if isinstance(acting_as_id,int):
            target=s.get(RbacAccount,acting_as_id)
            if target and target.active and target.role=='admin':
                acting_as={'id':target.id,'username':target.username,'role':'admin'}
        return Principal(username=ADMIN_USER,role='super_admin',permissions=SUPER_ADMIN_PERMISSION_OPTIONS,acting_as=acting_as)
    account_id=data.get('account_id')
    if not isinstance(account_id,int) or row.account_id!=account_id: raise HTTPException(401,'Session expired')
    account=s.get(RbacAccount,account_id)
    if not account or not account.active or account.username!=username: raise HTTPException(401,'Session expired')
    role_permissions=allowed_permissions(account.role)
    stored_permissions=account.permissions if isinstance(account.permissions,list) else []
    permissions=frozenset(value for value in stored_permissions if isinstance(value,str) and value in role_permissions)
    return Principal(username=account.username,role=account.role,permissions=permissions,account_id=account.id)

app=FastAPI(title='IT Club Management API',version='1.0.0',docs_url=None if APP_ENV=='production' else '/docs',redoc_url=None if APP_ENV=='production' else '/redoc',openapi_url=None if APP_ENV=='production' else '/openapi.json')
app.include_router(create_ghost_terminal_router(cors_origins, allow_loopback_development=APP_ENV=='development'))

@app.exception_handler(RequestValidationError)
async def sanitized_validation_error(request:Request,error:RequestValidationError):
    return JSONResponse({'detail':'Request validation failed.'},status_code=422)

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
API_RATE_LIMIT=10000 if APP_ENV=='test' else 120
API_RATE_WINDOW_SECONDS=60

class ApiRateLimitMiddleware:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope['method']=='OPTIONS' or not scope.get('path','').startswith('/api/'):
            await self.app(scope,receive,send)
            return
        address=(scope.get('client') or ('unknown',0))[0]
        try: retry=rate_limiter.retry_after((address,'api-global'),API_RATE_LIMIT,API_RATE_WINDOW_SECONDS)
        except RedisError:
            response=JSONResponse({'detail':'Rate limiting is temporarily unavailable.'},status_code=503)
            await response(scope,receive,send)
            return
        if retry is not None:
            response=JSONResponse({'detail':'Too many requests. Please try again later.'},status_code=429,headers={'Retry-After':str(retry)})
            await response(scope,receive,send)
            return
        await self.app(scope,receive,send)

app.add_middleware(ApiRateLimitMiddleware)
app.add_middleware(CORSMiddleware,allow_origins=cors_origins,allow_credentials=True,allow_methods=['GET','POST','PATCH','DELETE'],allow_headers=['Content-Type','X-CSRF-Token'])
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

def record_failed_login(username):
    username_digest=hashlib.sha256(username.casefold().encode('utf-8')).hexdigest()
    try: retry=rate_limiter.retry_after((username_digest,'admin-login-failure'),20,900)
    except RedisError: raise HTTPException(503,'Rate limiting is temporarily unavailable.')
    if retry is not None: raise HTTPException(429,'Too many sign-in attempts. Please try again later.',headers={'Retry-After':str(retry)})

class Login(BaseModel): username:str=Field(min_length=1,max_length=80); password:str=Field(min_length=1,max_length=256)
class LocalGhostTerminalSession(BaseModel): session_id:str=Field(min_length=1,max_length=80,pattern=r'^[A-Za-z0-9._:-]+$')
class AccountCreate(BaseModel):
    username:str=Field(min_length=3,max_length=80,pattern=r'^[A-Za-z0-9][A-Za-z0-9._@-]*$')
    password:str=Field(min_length=14,max_length=256)
    role:Literal['admin','member']
    permissions:Optional[list[str]]=None
class AccountUpdate(BaseModel):
    username:Optional[str]=Field(default=None,min_length=3,max_length=80,pattern=r'^[A-Za-z0-9][A-Za-z0-9._@-]*$')
    role:Optional[Literal['admin','member']]=None
    active:Optional[bool]=None
    permissions:Optional[list[str]]=None
class PasswordReset(BaseModel): password:str=Field(min_length=14,max_length=256)
class MemberDraftInput(BaseModel): title:str=Field(min_length=1,max_length=160); data:dict=Field(default_factory=dict)
class Submission(BaseModel):
    name:str=Field(min_length=2,max_length=160); email:EmailStr; data:dict=Field(default_factory=dict)
class SelectionCheck(BaseModel):
    reference:str=Field(pattern=r'^(?:[A-Fa-f0-9]{12}|[A-Fa-f0-9]{32})$')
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
    homepage=public_site_file('index.html')
    if homepage: return FileResponse(homepage)
    return {
        'service':app.title,
        'message':'The public website is served separately from this API.',
        'health':'/api/health',
        'documentation':app.docs_url,
    }

@app.get('/api/local/ghost-terminal/csrf')
def local_ghost_terminal_csrf(request:Request,response:Response):
    validate_local_ghost_terminal_request(request,APP_ENV,cors_origins)
    token=request.cookies.get('itclub_ghost_terminal_csrf')
    if not token or not re.fullmatch(r'[A-Za-z0-9_-]{32}',token): token=secrets.token_urlsafe(24)
    response.set_cookie('itclub_ghost_terminal_csrf',token,httponly=False,secure=COOKIE_SECURE,samesite='strict',path='/api/local/ghost-terminal')
    response.headers['Cache-Control']='no-store'
    return {'csrf_token':token}

async def local_ghost_terminal_session_body(request:Request):
    try:
        return LocalGhostTerminalSession.model_validate(await request.json())
    except (TypeError,ValueError):
        raise HTTPException(422,'Invalid terminal session.')

@app.post('/api/local/ghost-terminal')
async def start_local_ghost_terminal(request:Request):
    if APP_ENV!='development': raise HTTPException(404,'Local desktop launcher is disabled.')
    body=await local_ghost_terminal_session_body(request)
    csrf(request,'itclub_ghost_terminal_csrf')
    return launch_local_ghost_terminal(request,APP_ENV,cors_origins,body.session_id)

@app.post('/api/local/ghost-terminal/stop')
async def stop_local_ghost_terminal_route(request:Request):
    if APP_ENV!='development': raise HTTPException(404,'Local desktop launcher is disabled.')
    body=await local_ghost_terminal_session_body(request)
    csrf(request,'itclub_ghost_terminal_csrf')
    return stop_local_ghost_terminal(request,APP_ENV,cors_origins,body.session_id)

@app.post('/api/auth/login',dependencies=[login_rate_limit])
def login(body:Login,response:Response,s:Session=Depends(db)):
    submitted_username=body.username.strip()
    account=None
    if hmac.compare_digest(submitted_username.encode('utf-8'),ADMIN_USER.encode('utf-8')):
        if not valid_admin_password(body.password):
            record_failed_login(submitted_username)
            raise HTTPException(401,'Invalid username or password')
        username=ADMIN_USER
        role='super_admin'
        permissions=SUPER_ADMIN_PERMISSION_OPTIONS
        account_id=None
    else:
        account=s.scalar(select(RbacAccount).where(RbacAccount.username==submitted_username.casefold()))
        if not account or not account.active:
            _verify_argon2(_dummy_password_digest,body.password)
            record_failed_login(submitted_username)
            raise HTTPException(401,'Invalid username or password')
        if not valid_account_password(body.password,account):
            if not account.password_digest.startswith('$argon2id$'):
                _verify_argon2(_dummy_password_digest,body.password)
            record_failed_login(submitted_username)
            raise HTTPException(401,'Invalid username or password')
        if not account.password_digest.startswith('$argon2id$'):
            account.password_salt=''
            account.password_digest=password_hash(body.password)
            s.commit()
        username=account.username
        role=account.role
        permissions=frozenset(value for value in (account.permissions or []) if isinstance(value,str) and value in allowed_permissions(role))
        account_id=account.id
    now=datetime.now(timezone.utc)
    s.execute(delete(AdminSession).where(or_(AdminSession.revoked.is_(True),AdminSession.expires_at<=now)))
    token=signer.dumps({'user':username,'account_id':account_id,'nonce':secrets.token_urlsafe(16)})
    s.add(AdminSession(token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=now+timedelta(hours=8),account_id=account_id)); s.commit()
    response.set_cookie('itclub_admin',token,httponly=True,secure=COOKIE_SECURE,samesite='strict',max_age=28800,path='/')
    response.set_cookie('itclub_csrf',secrets.token_urlsafe(24),httponly=False,secure=COOKIE_SECURE,samesite='strict',max_age=28800,path='/')
    audit(s,username,'login','session'); return {'authenticated':True,'username':username,'role':role,'permissions':sorted(permissions),'is_super_admin':role=='super_admin','acting_as':None}
@app.post('/api/auth/logout')
def logout(request:Request,response:Response,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    csrf(request)
    token=request.cookies.get('itclub_admin'); row=s.scalar(select(AdminSession).where(AdminSession.token_hash==hashlib.sha256(token.encode()).hexdigest()))
    if row: row.revoked=True; s.commit()
    response.delete_cookie('itclub_admin',path='/'); response.delete_cookie('itclub_csrf',path='/'); audit(s,user.username,'logout','session'); return {'ok':True}
@app.get('/api/auth/me')
def me(user:Principal=Depends(current_admin)):
    return {'username':user.username,'authenticated':True,'role':user.role,'permissions':sorted(user.permissions),'is_super_admin':user.is_super_admin,'acting_as':user.acting_as}

def serialize_account(account):
    permissions=account.permissions if isinstance(account.permissions,list) else []
    permissions=sorted(value for value in permissions if isinstance(value,str) and value in allowed_permissions(account.role))
    return {'id':account.id,'username':account.username,'role':account.role,'active':account.active,
            'permissions':permissions,'created_by':account.created_by,'created_at':account.created_at.isoformat(),
            'updated_at':account.updated_at.isoformat()}

def ensure_super_admin(principal):
    if not principal.is_super_admin: raise HTTPException(403,'Super Admin access required')

def provided_fields(model):
    fields=getattr(model,'model_fields_set',None)
    return fields if fields is not None else getattr(model,'__fields_set__',set())

def reserve_username(username,s,exclude_id=None):
    normalized=username.strip().casefold()
    if not normalized or hmac.compare_digest(normalized.encode('utf-8'),ADMIN_USER.casefold().encode('utf-8')):
        raise HTTPException(409,'This username is reserved for the Super Admin.')
    query=select(RbacAccount).where(RbacAccount.username==normalized)
    existing=s.scalar(query)
    if existing and existing.id!=exclude_id: raise HTTPException(409,'Username is already in use.')
    return normalized

def rotate_super_admin_session(request,response,s,view_as_account_id=None):
    old_token=request.cookies.get('itclub_admin')
    row=s.scalar(select(AdminSession).where(AdminSession.token_hash==hashlib.sha256(old_token.encode()).hexdigest()))
    if not row or row.account_id is not None: raise HTTPException(401,'Session expired')
    claims={'user':ADMIN_USER,'account_id':None,'nonce':secrets.token_urlsafe(16)}
    if view_as_account_id is not None: claims['view_as_account_id']=view_as_account_id
    new_token=signer.dumps(claims)
    row.token_hash=hashlib.sha256(new_token.encode()).hexdigest()
    s.commit()
    response.set_cookie('itclub_admin',new_token,httponly=True,secure=COOKIE_SECURE,samesite='strict',max_age=28800,path='/')

@app.get('/api/super-admin/permissions')
def permission_options(user:Principal=Depends(current_admin)):
    ensure_super_admin(user)
    return {
        'admin':{'assignable':sorted(ADMIN_PERMISSION_OPTIONS),'default':sorted(ADMIN_DEFAULT_PERMISSIONS)},
        'member':{'assignable':sorted(MEMBER_PERMISSION_OPTIONS),'default':sorted(MEMBER_DEFAULT_PERMISSIONS)},
    }

@app.get('/api/super-admin/accounts')
def list_accounts(user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user)
    return [serialize_account(account) for account in s.scalars(select(RbacAccount).order_by(RbacAccount.created_at.desc(),RbacAccount.id.desc())).all()]

@app.post('/api/super-admin/accounts',status_code=201)
def create_account(body:AccountCreate,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user); csrf(request)
    username=reserve_username(body.username,s)
    permissions=normalized_permissions(body.role,body.permissions if body.permissions is not None else sorted(default_permissions(body.role)))
    account=RbacAccount(username=username,role=body.role,password_salt='',password_digest=password_hash(body.password),
                        active=True,permissions=permissions,created_by=user.username)
    s.add(account); s.commit(); s.refresh(account)
    audit(s,user.username,'create','account',account.id,json.dumps({'role':account.role,'permissions':permissions},separators=(',',':')))
    return serialize_account(account)

@app.patch('/api/super-admin/accounts/{account_id}')
def update_account(account_id:int,body:AccountUpdate,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user); csrf(request)
    account=s.get(RbacAccount,account_id)
    if not account: raise HTTPException(404,'Account not found')
    fields=provided_fields(body)
    if not fields: raise HTTPException(422,'At least one account field must be provided.')
    changes={}
    next_role=account.role
    role_changed=False
    if 'username' in fields:
        if body.username is None: raise HTTPException(422,'Username cannot be empty.')
        next_username=reserve_username(body.username,s,account.id)
        if next_username!=account.username: account.username=next_username; changes['username']=next_username
    if 'role' in fields:
        if body.role not in {'admin','member'}: raise HTTPException(422,'Role cannot be empty.')
        next_role=body.role
        if next_role!=account.role: account.role=next_role; role_changed=True; changes['role']=next_role
    if 'permissions' in fields:
        if body.permissions is None: raise HTTPException(422,'Permissions cannot be null.')
        account.permissions=normalized_permissions(next_role,body.permissions)
        changes['permissions']=account.permissions
    elif role_changed:
        account.permissions=sorted(default_permissions(next_role))
        changes['permissions']=account.permissions
    if 'active' in fields:
        if body.active is None: raise HTTPException(422,'Active state cannot be null.')
        if account.active!=body.active:
            account.active=body.active; changes['active']=body.active
            if not body.active:
                for session in s.scalars(select(AdminSession).where(AdminSession.account_id==account.id)).all(): session.revoked=True
    if not changes: raise HTTPException(422,'The update does not change this account.')
    s.commit()
    audit(s,user.username,'update','account',account.id,json.dumps(changes,separators=(',',':')))
    return serialize_account(account)

@app.post('/api/super-admin/accounts/{account_id}/reset-password')
def reset_account_password(account_id:int,body:PasswordReset,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user); csrf(request)
    account=s.get(RbacAccount,account_id)
    if not account: raise HTTPException(404,'Account not found')
    account.password_salt=''; account.password_digest=password_hash(body.password)
    for session in s.scalars(select(AdminSession).where(AdminSession.account_id==account.id)).all(): session.revoked=True
    s.commit(); audit(s,user.username,'reset_password','account',account.id)
    return {'reset':True,'account_id':account.id}

@app.delete('/api/super-admin/accounts/{account_id}')
def delete_account(account_id:int,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user); csrf(request)
    account=s.get(RbacAccount,account_id)
    if not account: raise HTTPException(404,'Account not found')
    username=account.username
    for session in s.scalars(select(AdminSession).where(AdminSession.account_id==account.id)).all(): session.revoked=True
    s.execute(delete(MemberDraft).where(MemberDraft.owner_id==account.id))
    s.delete(account); s.commit()
    audit(s,user.username,'delete','account',account_id,json.dumps({'username':username},separators=(',',':')))
    return {'deleted':True,'account_id':account_id}

@app.post('/api/super-admin/impersonate/{account_id}')
def start_admin_view(account_id:int,request:Request,response:Response,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user); csrf(request)
    account=s.get(RbacAccount,account_id)
    if not account or account.role!='admin' or not account.active: raise HTTPException(404,'Active Admin account not found')
    rotate_super_admin_session(request,response,s,account.id)
    audit(s,user.username,'start_admin_view','account',account.id)
    return {'username':user.username,'role':'super_admin','is_super_admin':True,'acting_as':{'id':account.id,'username':account.username,'role':'admin'}}

@app.delete('/api/super-admin/impersonate')
def stop_admin_view(request:Request,response:Response,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user); csrf(request)
    account_id=user.acting_as['id'] if user.acting_as else ''
    rotate_super_admin_session(request,response,s)
    if account_id: audit(s,user.username,'stop_admin_view','account',account_id)
    return {'username':user.username,'role':'super_admin','is_super_admin':True,'acting_as':None}

@app.get('/api/super-admin/audit')
def super_admin_audit(user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user)
    return [{'id':row.id,'actor':row.actor,'action':row.action,'resource':row.resource,'reference':row.resource_id,
             'detail':row.detail,'created_at':row.created_at.isoformat()} for row in s.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(500)).all()]

@app.get('/api/member/workspace')
def member_workspace(user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'workspace:read')
    rows=s.scalars(select(Record).where(Record.kind.in_(['event','project','content']),Record.status=='published').order_by(Record.updated_at.desc()).limit(200)).all()
    return [{'kind':row.kind,'title':row.name,'status':row.status,'updated_at':row.updated_at.isoformat()} for row in rows]

def serialize_draft(draft):
    return {'id':draft.id,'title':draft.title,'data':draft.payload,'created_at':draft.created_at.isoformat(),'updated_at':draft.updated_at.isoformat()}

@app.get('/api/member/drafts')
def list_member_drafts(user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'drafts:read')
    query=select(MemberDraft).order_by(MemberDraft.updated_at.desc())
    if not user.is_super_admin: query=query.where(MemberDraft.owner_id==user.account_id)
    return [serialize_draft(draft) for draft in s.scalars(query.limit(200)).all()]

@app.post('/api/member/drafts',status_code=201)
def create_member_draft(body:MemberDraftInput,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'drafts:create'); csrf(request)
    if user.account_id is None: raise HTTPException(403,'A member account is required to create an assigned draft.')
    if not body.title.strip(): raise HTTPException(422,'Draft title is required.')
    draft=MemberDraft(owner_id=user.account_id,title=body.title.strip(),payload=clean_payload(body.data))
    s.add(draft); s.commit(); s.refresh(draft)
    audit(s,user.username,'create','member_draft',draft.id)
    return serialize_draft(draft)

@app.patch('/api/member/drafts/{draft_id}')
def update_member_draft(draft_id:int,body:MemberDraftInput,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'drafts:update'); csrf(request)
    if not body.title.strip(): raise HTTPException(422,'Draft title is required.')
    query=select(MemberDraft).where(MemberDraft.id==draft_id)
    if not user.is_super_admin: query=query.where(MemberDraft.owner_id==user.account_id)
    draft=s.scalar(query)
    if not draft: raise HTTPException(404,'Draft not found')
    draft.title=body.title.strip(); draft.payload=clean_payload(body.data); draft.updated_at=datetime.now(timezone.utc)
    s.commit(); audit(s,user.username,'update','member_draft',draft.id)
    return serialize_draft(draft)

def csrf(request:Request,cookie_name='itclub_csrf'):
    cookie=request.cookies.get(cookie_name); header=request.headers.get('X-CSRF-Token')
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
        if isinstance(v,str) and len(v)>5000: raise HTTPException(422,'A submitted field is too long.')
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
    record=s.scalar(select(Record).where(Record.kind=='membership',Record.public_id==body.reference.upper()))
    if not record:
        return {'result':'not_found','message':'No matching application was found. Check your reference or contact the IT Club team.'}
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
RECORD_READ_PERMISSION={
    'membership':'submissions:read','registration':'submissions:read','contact':'submissions:read',
    'event':'events:read','project':'projects:read','content':'content:read','team':'team:manage',
}
RECORD_CREATE_PERMISSION={'event':'events:create','project':'projects:create','content':'content:create','team':'team:manage'}
RECORD_UPDATE_PERMISSION={
    'membership':'submissions:moderate','registration':'submissions:moderate','contact':'submissions:moderate',
    'event':'events:update','project':'projects:update','content':'content:update','team':'team:manage',
}
RECORD_DELETE_PERMISSION={
    'membership':'submissions:delete','registration':'submissions:delete','contact':'submissions:delete',
    'event':'events:delete','project':'projects:delete','content':'content:delete','team':'team:manage',
}

@app.get('/api/admin/overview')
def overview(user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'overview:read')
    visible_kinds=[kind for kind in MANAGED_RECORD_KINDS if has_permission(user,RECORD_READ_PERMISSION[kind])]
    counts={kind:(s.scalar(select(func.count()).select_from(Record).where(Record.kind==kind)) or 0) if kind in visible_kinds else 0 for kind in MANAGED_RECORD_KINDS}
    latest=s.scalars(select(Record).where(Record.kind.in_(visible_kinds)).order_by(Record.created_at.desc()).limit(8)).all() if visible_kinds else []
    return {'counts':counts,'recent':[serialize(r) for r in latest]}
def serialize(r): return {'id':r.id,'reference':r.public_id,'kind':r.kind,'status':r.status,'name':r.name,'email':r.email,'data':r.payload,'created_at':r.created_at.isoformat()}
@app.get('/api/admin/records/{kind}')
def list_records(kind:str,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    if kind not in MANAGED_RECORD_KINDS: raise HTTPException(404,'Unknown resource')
    require_permission(user,RECORD_READ_PERMISSION[kind])
    return [serialize(r) for r in s.scalars(select(Record).where(Record.kind==kind).order_by(Record.created_at.desc()).limit(500)).all()]
@app.post('/api/admin/records/{kind}')
def add_record(kind:str,body:ContentInput,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    csrf(request)
    if kind not in {'event','project','team','content'}: raise HTTPException(403,'This resource cannot be created here')
    require_permission(user,RECORD_CREATE_PERMISSION[kind])
    status='published' if kind!='content' else 'draft'
    r=Record(kind=kind,name=body.title,payload=clean_payload(body.data),status=status); s.add(r); s.commit(); s.refresh(r); audit(s,user.username,'create',kind,r.public_id); return serialize(r)
@app.patch('/api/admin/records/{record_id}')
def update_record(record_id:int,body:UpdateRecord,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    csrf(request); r=s.get(Record,record_id)
    if not r: raise HTTPException(404,'Record not found')
    permission=RECORD_UPDATE_PERMISSION.get(r.kind)
    if not permission: raise HTTPException(403,'Permission denied')
    require_permission(user,permission)
    if body.status is not None:
        if body.status not in {'new','reviewing','approved','rejected','read','replied','published','draft','cancelled','completed'}: raise HTTPException(422,'Invalid status')
        if r.kind=='content' and body.status=='published': require_permission(user,'content:publish')
        r.status=body.status
    if body.data is not None: r.payload=clean_payload(body.data)
    r.updated_at=datetime.now(timezone.utc); s.commit(); audit(s,user.username,'update',r.kind,r.public_id); return serialize(r)
@app.delete('/api/admin/records/{record_id}')
def delete_record(record_id:int,request:Request,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    csrf(request); r=s.get(Record,record_id)
    if not r: raise HTTPException(404,'Record not found')
    kind,rid=r.kind,r.public_id
    permission=RECORD_DELETE_PERMISSION.get(kind)
    if not permission: raise HTTPException(403,'Permission denied')
    require_permission(user,permission)
    s.delete(r); s.commit(); audit(s,user.username,'delete',kind,rid); return {'deleted':True}
@app.get('/api/admin/audit')
def audit_logs(user:Principal=Depends(current_admin),s:Session=Depends(db)):
    ensure_super_admin(user)
    return [{'id':a.id,'actor':a.actor,'action':a.action,'resource':a.resource,'reference':a.resource_id,'detail':a.detail,'created_at':a.created_at.isoformat()} for a in s.scalars(select(Audit).order_by(Audit.created_at.desc()).limit(300)).all()]
@app.get('/api/admin/export/{kind}')
def export(kind:str,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    if kind not in MANAGED_RECORD_KINDS: raise HTTPException(404,'Unknown resource')
    require_permission(user,RECORD_READ_PERMISSION[kind])
    rows=s.scalars(select(Record).where(Record.kind==kind).order_by(Record.created_at.desc())).all(); out=io.StringIO(); w=csv.writer(out); w.writerow(['reference','kind','status','name','email','created_at','data'])
    for r in rows: w.writerow([csv_safe(value) for value in [r.public_id,r.kind,r.status,r.name,r.email,r.created_at.isoformat(),str(r.payload)]])
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={kind}.csv'})

def csv_safe(value):
    text=str(value)
    if text.lstrip(' ').startswith(('=','+','-','@','\t','\r','\n')): return "'"+text
    return text

MAX_IMAGE_DIMENSION=8192
MAX_IMAGE_PIXELS=16_000_000

def valid_image_dimensions(width,height):
    return 0<width<=MAX_IMAGE_DIMENSION and 0<height<=MAX_IMAGE_DIMENSION and width*height<=MAX_IMAGE_PIXELS

def valid_png(data):
    signature=b'\x89PNG\r\n\x1a\n'
    if not data.startswith(signature): return False
    offset=len(signature); width=height=bit_depth=color_type=interlace=None; idat_chunks=[]; seen_idat=False; ended_idat=False; seen_palette=False
    while offset<len(data):
        if offset+12>len(data): return False
        length=int.from_bytes(data[offset:offset+4],'big'); chunk_type=data[offset+4:offset+8]
        chunk_end=offset+12+length
        if chunk_end>len(data) or not re.fullmatch(rb'[A-Za-z]{4}',chunk_type): return False
        chunk_data=data[offset+8:offset+8+length]
        checksum=int.from_bytes(data[offset+8+length:chunk_end],'big')
        if zlib.crc32(chunk_type+chunk_data)&0xffffffff!=checksum: return False
        if offset==len(signature):
            if chunk_type!=b'IHDR' or length!=13: return False
            width=int.from_bytes(chunk_data[:4],'big'); height=int.from_bytes(chunk_data[4:8],'big')
            bit_depth=chunk_data[8]; color_type=chunk_data[9]; compression=chunk_data[10]; filtering=chunk_data[11]; interlace=chunk_data[12]
            valid_depths={0:{1,2,4,8,16},2:{8,16},3:{1,2,4,8},4:{8,16},6:{8,16}}
            if not valid_image_dimensions(width,height) or bit_depth not in valid_depths.get(color_type,set()) or compression!=0 or filtering!=0 or interlace not in {0,1}: return False
        elif chunk_type==b'IHDR':
            return False
        elif chunk_type==b'PLTE':
            if seen_idat or seen_palette or length<3 or length>768 or length%3 or color_type in {0,4}:
                return False
            if color_type==3 and length//3>2**bit_depth:
                return False
            seen_palette=True
        elif chunk_type==b'IDAT':
            if ended_idat: return False
            seen_idat=True; idat_chunks.append(chunk_data)
        elif seen_idat and chunk_type!=b'IEND':
            ended_idat=True
        if chunk_type not in {b'IHDR',b'PLTE',b'IDAT',b'IEND'} and not chunk_type[0]&0x20: return False
        if chunk_type==b'IEND':
            if length or not seen_idat or chunk_end!=len(data) or (color_type==3 and not seen_palette): return False
            channels={0:1,2:3,3:1,4:2,6:4}[color_type]
            passes=((0,0,1,1),) if not interlace else ((0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),(0,2,2,4),(1,0,2,2),(0,1,1,2))
            expected=0
            for start_x,start_y,step_x,step_y in passes:
                pass_width=max(0,(width-start_x+step_x-1)//step_x); pass_height=max(0,(height-start_y+step_y-1)//step_y)
                if pass_width and pass_height: expected+=((pass_width*channels*bit_depth+7)//8+1)*pass_height
            try:
                decompressor=zlib.decompressobj(); decompressed=0
                for compressed in idat_chunks:
                    pending=compressed
                    while pending:
                        expanded=decompressor.decompress(pending,65536)
                        remainder=decompressor.unconsumed_tail
                        if remainder and len(remainder)==len(pending) and not expanded: return False
                        decompressed+=len(expanded)
                        if decompressed>expected: return False
                        pending=remainder
                if decompressor.unused_data or not decompressor.eof: return False
                expanded=decompressor.flush(65536); decompressed+=len(expanded)
                return decompressed==expected
            except zlib.error:
                return False
        offset=chunk_end
    return False

def valid_jpeg(data):
    if len(data)<12 or not data.startswith(b'\xff\xd8\xff') or not data.endswith(b'\xff\xd9'): return False
    offset=2; dimensions=None
    sof_markers={0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf}
    while offset<len(data):
        if data[offset]!=0xff: return False
        while offset<len(data) and data[offset]==0xff: offset+=1
        if offset>=len(data): return False
        marker=data[offset]; offset+=1
        if marker==0xd9: return False
        if marker in {0xd8,0x01} or 0xd0<=marker<=0xd7: continue
        if offset+2>len(data): return False
        length=int.from_bytes(data[offset:offset+2],'big')
        if length<2 or offset+length>len(data): return False
        if marker in sof_markers:
            if length<8: return False
            height=int.from_bytes(data[offset+3:offset+5],'big'); width=int.from_bytes(data[offset+5:offset+7],'big')
            if not valid_image_dimensions(width,height): return False
            dimensions=(width,height)
        if marker==0xda:
            scan=data[offset+length:]
            return dimensions is not None and len(scan)>2 and scan.endswith(b'\xff\xd9')
        offset+=length
    return False

def valid_webp(data):
    if len(data)<20 or data[:4]!=b'RIFF' or data[8:12]!=b'WEBP' or int.from_bytes(data[4:8],'little')+8!=len(data): return False
    offset=12; dimensions=None; has_image=False
    while offset<len(data):
        if offset+8>len(data): return False
        chunk_type=data[offset:offset+4]; length=int.from_bytes(data[offset+4:offset+8],'little'); start=offset+8; end=start+length
        if end>len(data): return False
        chunk=data[start:end]
        if chunk_type==b'VP8X' and length>=10:
            width=1+int.from_bytes(chunk[4:7],'little'); height=1+int.from_bytes(chunk[7:10],'little')
            dimensions=(width,height)
        elif chunk_type==b'VP8 ' and length>=10 and chunk[3:6]==b'\x9d\x01\x2a':
            dimensions=(int.from_bytes(chunk[6:8],'little')&0x3fff,int.from_bytes(chunk[8:10],'little')&0x3fff); has_image=True
        elif chunk_type==b'VP8L' and length>=5 and chunk[0]==0x2f:
            if dimensions is None:
                dimensions=(1+(((chunk[2]&0x3f)<<8)|chunk[1]),1+(((chunk[4]&0x0f)<<10)|(chunk[3]<<2)|((chunk[2]&0xc0)>>6)))
            has_image=True
        offset=end+(length&1)
    return offset==len(data) and has_image and dimensions is not None and valid_image_dimensions(*dimensions)

def valid_image_content(content_type,data):
    if content_type=='image/png': return valid_png(data)
    if content_type=='image/jpeg': return valid_jpeg(data)
    if content_type=='image/webp': return valid_webp(data)
    return False

def media_root():
    root=Path(os.path.realpath(os.getenv('MEDIA_DIR','./media')))
    public_directories=[(SITE_ROOT/name).resolve() for name in PUBLIC_SITE_DIRECTORIES]
    if any(root==public or root.is_relative_to(public) for public in public_directories):
        raise HTTPException(500,'Media storage must be outside public site directories.')
    return str(root)

@app.get('/api/admin/media/{filename}')
def download_media(filename:str,user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'media:read')
    media_types={'png':'image/png','jpg':'image/jpeg','webp':'image/webp'}
    match=re.fullmatch(r'([0-9a-f]{32})\.(png|jpg|webp)',filename)
    if not match: raise HTTPException(404,'Media not found')
    root=media_root(); path=os.path.realpath(os.path.join(root,filename))
    if os.path.dirname(path)!=root or not os.path.isfile(path): raise HTTPException(404,'Media not found')
    audit(s,user.username,'download','media',filename)
    return FileResponse(path,media_type=media_types[match.group(2)],filename=filename,
                        headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})

@app.post('/api/admin/media')
def upload_media(request:Request,file:UploadFile=File(...),user:Principal=Depends(current_admin),s:Session=Depends(db)):
    require_permission(user,'media:upload')
    csrf(request); allowed={'image/png':'png','image/jpeg':'jpg','image/webp':'webp'}
    if file.content_type not in allowed: raise HTTPException(415,'Only PNG, JPEG and WebP images are allowed')
    filename=file.filename or ''
    if not filename or '/' in filename or '\\' in filename or '.' not in filename or filename.startswith('.'):
        raise HTTPException(415,'Upload a file with a supported image extension')
    extension=filename.rsplit('.',1)[1].lower()
    expected_extensions={'image/png':{'png'},'image/jpeg':{'jpg','jpeg'},'image/webp':{'webp'}}
    if extension not in expected_extensions[file.content_type]: raise HTTPException(415,'File extension does not match the declared image type')
    data=file.file.read(MAX_MEDIA_UPLOAD_BYTES+1)
    if len(data)>MAX_MEDIA_UPLOAD_BYTES: raise HTTPException(413,'Maximum upload size is 5 MB')
    if not valid_image_content(file.content_type,data): raise HTTPException(415,'Uploaded file is not a complete, valid image of the declared type')
    # Store files outside executable source tree; configure MEDIA_DIR to a persistent private volume.
    root=media_root(); os.makedirs(root,mode=0o750,exist_ok=True); name=uuid4().hex+'.'+allowed[file.content_type]
    path=os.path.join(root,name)
    with open(path,'xb') as f: f.write(data)
    audit(s,user.username,'upload','media',name); return {'filename':name,'stored':True,'note':'Serve uploads through an authenticated/static media service; do not execute uploaded files.'}

@app.middleware('http')
async def security_headers(request:Request,call_next):
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='strict-origin-when-cross-origin'
    sandbox_runner=request.url.path=='/code-runner.html'
    response.headers['X-Frame-Options']='SAMEORIGIN' if sandbox_runner else 'DENY'
    response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
    content_type=response.headers.get('content-type','')
    if content_type.startswith('text/html'):
        page=public_site_file(request.url.path.lstrip('/') or 'index.html')
        content=page.read_bytes() if page else getattr(response,'body',None)
        if isinstance(content,bytes):
            websocket_sources=() if sandbox_runner else websocket_sources_for_origin(str(request.base_url),APP_ENV!='production')
            response.headers['Content-Security-Policy']=legacy_content_security_policy(content,sandbox_runner,websocket_sources)
    else:
        response.headers['Content-Security-Policy']=api_content_security_policy()
    if request.url.path in {'/api/admin','/api/public/selection-check'} or request.url.path.startswith(('/api/admin/','/api/auth/')):
        response.headers['Cache-Control']='private, no-store'
    if APP_ENV=='production': response.headers['Strict-Transport-Security']='max-age=31536000'
    return response

@app.get('/{site_path:path}',include_in_schema=False)
def public_site_route(site_path:str):
    page=public_site_file(site_path)
    if page: return FileResponse(page)
    if site_path=='terminal.html': raise HTTPException(404,'Not Found')

    relative=PurePosixPath(site_path)
    first=relative.parts[0] if relative.parts else ''
    if first in PRIVATE_SITE_ROOTS or first.startswith('.') or first in {'api','docs','openapi.json','redoc'}:
        raise HTTPException(404,'Not Found')
    if relative.suffix.lower() in STATIC_ASSET_SUFFIXES:
        raise HTTPException(404,'Not Found')

    homepage=public_site_file('index.html')
    if homepage: return FileResponse(homepage)
    raise HTTPException(404,'Not Found')
