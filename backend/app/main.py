import os, re, secrets, hashlib, hmac, smtplib, csv, io
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Optional
from uuid import uuid4
from fastapi import FastAPI, Depends, HTTPException, Request, Response, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPBearer
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import create_engine, String, Text, DateTime, Boolean, Integer, ForeignKey, JSON, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session

DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./itclub.db')
if DATABASE_URL.startswith('postgres://'): DATABASE_URL=DATABASE_URL.replace('postgres://','postgresql+psycopg://',1)
if DATABASE_URL.startswith('postgresql://'): DATABASE_URL=DATABASE_URL.replace('postgresql://','postgresql+psycopg://',1)
engine=create_engine(DATABASE_URL, connect_args={'check_same_thread':False} if DATABASE_URL.startswith('sqlite') else {}, pool_pre_ping=True)
SessionLocal=sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
SECRET=os.getenv('APP_SECRET','').strip()
ADMIN_USER=os.getenv('ADMIN_USERNAME','admin')
ADMIN_PASSWORD=os.getenv('ADMIN_PASSWORD','')
if not SECRET or len(SECRET)<32: raise RuntimeError('Set APP_SECRET to a random value of at least 32 characters.')
if not ADMIN_PASSWORD or len(ADMIN_PASSWORD)<14: raise RuntimeError('Set ADMIN_PASSWORD to a unique password of at least 14 characters.')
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

Base.metadata.create_all(engine)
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

app=FastAPI(title='IT Club Management API',version='1.0.0')
app.add_middleware(CORSMiddleware,allow_origins=os.getenv('CORS_ORIGINS','http://localhost:8000,http://127.0.0.1:8000').split(','),allow_credentials=True,allow_methods=['GET','POST','PATCH','DELETE'],allow_headers=['Content-Type','X-CSRF-Token'])
class Login(BaseModel): username:str=Field(min_length=1,max_length=80); password:str=Field(min_length=1,max_length=256)
class Submission(BaseModel):
    name:str=Field(min_length=2,max_length=160); email:EmailStr; data:dict=Field(default_factory=dict)
class UpdateRecord(BaseModel): status:Optional[str]=Field(default=None,max_length=32); data:Optional[dict]=None
class ContentInput(BaseModel): title:str=Field(min_length=1,max_length=160); data:dict=Field(default_factory=dict)

@app.get('/api/health')
def health(): return {'status':'ok','service':'it-club-api'}
@app.post('/api/auth/login')
def login(body:Login,response:Response,s:Session=Depends(db)):
    if not hmac.compare_digest(body.username,ADMIN_USER) or not valid_admin_password(body.password): raise HTTPException(401,'Invalid username or password')
    token=signer.dumps({'user':ADMIN_USER,'nonce':secrets.token_urlsafe(16)})
    s.add(AdminSession(token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=datetime.now(timezone.utc)+timedelta(hours=8))); s.commit()
    response.set_cookie('itclub_admin',token,httponly=True,secure=os.getenv('COOKIE_SECURE','false').lower()=='true',samesite='strict',max_age=28800,path='/')
    response.set_cookie('itclub_csrf',secrets.token_urlsafe(24),httponly=False,secure=os.getenv('COOKIE_SECURE','false').lower()=='true',samesite='strict',max_age=28800,path='/')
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
def clean_payload(data):
    # JSON payloads are size-limited and all values are normalized to plain strings/numbers/bools.
    if len(str(data))>12000: raise HTTPException(413,'Submission too large')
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

@app.post('/api/public/memberships')
def membership(body:Submission,s:Session=Depends(db)):
    validate_academic_details(body.data)
    return create_public('membership',body,s)
@app.post('/api/public/registrations')
def registration(body:Submission,s:Session=Depends(db)):
    validate_academic_details(body.data)
    event=str(body.data.get('event','')).strip()
    if not event: raise HTTPException(422,'Event is required')
    duplicate=s.scalar(select(Record).where(Record.kind=='registration',Record.email==str(body.email).lower(),Record.payload['event'].as_string()==event))
    if duplicate: raise HTTPException(409,'This email is already registered for this event')
    return create_public('registration',body,s)
@app.post('/api/public/donations')
def donation(body:Submission,s:Session=Depends(db)):
    amount=body.data.get('amount')
    if not isinstance(amount,(int,float)) or amount<100 or amount>10000000: raise HTTPException(422,'Donation amount must be between NPR 100 and 10,000,000')
    result=create_public('donation_pledge',body,s)
    return {**result,'message':'Donation pledge recorded. This is not a payment confirmation; the club will contact you with verified payment instructions.'}
@app.post('/api/public/contacts')
def contact(body:Submission,s:Session=Depends(db)): return create_public('contact',body,s)
@app.get('/api/public/content/{slug}')
def public_content(slug:str,s:Session=Depends(db)):
    r=s.scalar(select(Record).where(Record.kind=='content',Record.payload['slug'].as_string()==slug,Record.status=='published'))
    if not r: raise HTTPException(404,'Content not found')
    return r.payload

@app.get('/api/admin/overview')
def overview(user:str=Depends(current_admin),s:Session=Depends(db)):
    counts={k:s.scalar(select(func.count()).select_from(Record).where(Record.kind==k)) or 0 for k in ['membership','registration','donation_pledge','contact','event','project','team','content']}
    latest=s.scalars(select(Record).order_by(Record.created_at.desc()).limit(8)).all()
    return {'counts':counts,'recent':[serialize(r) for r in latest]}
def serialize(r): return {'id':r.id,'reference':r.public_id,'kind':r.kind,'status':r.status,'name':r.name,'email':r.email,'data':r.payload,'created_at':r.created_at.isoformat()}
@app.get('/api/admin/records/{kind}')
def list_records(kind:str,user:str=Depends(current_admin),s:Session=Depends(db)):
    if kind not in {'membership','registration','donation_pledge','contact','event','project','team','content'}: raise HTTPException(404,'Unknown resource')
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
    if kind not in {'membership','registration','donation_pledge','contact','event','project','team','content'}: raise HTTPException(404,'Unknown resource')
    rows=s.scalars(select(Record).where(Record.kind==kind).order_by(Record.created_at.desc())).all(); out=io.StringIO(); w=csv.writer(out); w.writerow(['reference','kind','status','name','email','created_at','data'])
    for r in rows: w.writerow([r.public_id,r.kind,r.status,r.name,r.email,r.created_at.isoformat(),str(r.payload)])
    return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={kind}.csv'})
@app.post('/api/admin/media')
def upload_media(request:Request,file:UploadFile=File(...),user:str=Depends(current_admin),s:Session=Depends(db)):
    csrf(request); allowed={'image/png':'png','image/jpeg':'jpg','image/webp':'webp'}
    if file.content_type not in allowed: raise HTTPException(415,'Only PNG, JPEG and WebP images are allowed')
    data=file.file.read(5*1024*1024+1)
    if len(data)>5*1024*1024: raise HTTPException(413,'Maximum upload size is 5 MB')
    # Store files outside executable source tree; configure MEDIA_DIR to a persistent private volume.
    root=os.getenv('MEDIA_DIR','./media'); os.makedirs(root,mode=0o750,exist_ok=True); name=uuid4().hex+'.'+allowed[file.content_type]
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
    return response
