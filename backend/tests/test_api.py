import atexit
import asyncio
import csv
import io
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest
from fastapi import HTTPException
from starlette.requests import Request
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
os.environ['APP_ENV']='test'
os.environ['APP_SECRET']='test-secret-key-that-is-long-enough-123456789'
os.environ['ADMIN_USERNAME']='admin'
os.environ['ADMIN_PASSWORD']='test-password-that-is-long-enough'
test_database_directory = tempfile.TemporaryDirectory(prefix='itclub-tests-')
test_database_path = Path(test_database_directory.name) / 'test_itclub.db'
os.environ['DATABASE_URL']=f"sqlite:///{test_database_path.as_posix()}"
os.environ['COOKIE_SECURE']='false'
from fastapi.testclient import TestClient
from app.main import AdminSession, ApiRequestSizeLimitMiddleware, Base, MAX_MEDIA_REQUEST_BYTES, Record, SessionLocal, app, engine, login_rate_limit, MediaRequestSizeLimitMiddleware, RateLimiter

def cleanup_test_database():
    engine.dispose()
    test_database_directory.cleanup()

atexit.register(cleanup_test_database)
Base.metadata.create_all(engine)
client=TestClient(app)
def test_api_root_describes_service_entrypoints():
    response=client.get('/')

    assert response.status_code==200
    assert response.json()=={
        'service':'IT Club Management API',
        'message':'The public website is served separately from this API.',
        'health':'/api/health',
        'documentation':'/docs',
    }

def test_health():
    r=client.get('/api/health'); assert r.status_code==200 and r.json()['status']=='ok'

def test_native_ghost_terminal_launcher_is_disabled_in_test_environment():
    response=client.post('/api/local/ghost-terminal')
    assert response.status_code==404
    assert response.json()=={'detail':'Local desktop launcher is disabled.'}

def test_health_reports_database_unavailability_without_leaking_details():
    from app.main import health
    class UnavailableSession:
        def execute(self,statement): raise SQLAlchemyError('private database connection detail')
    with pytest.raises(HTTPException) as error:
        health(UnavailableSession())
    assert error.value.status_code==503
    assert error.value.detail=='Service temporarily unavailable'

def test_health_reports_redis_unavailability_without_leaking_details(monkeypatch):
    from app.main import health
    from redis.exceptions import RedisError
    class ReadySession:
        def execute(self,statement): return None
    class UnavailableRedis:
        def ping(self): raise RedisError('private Redis connection detail')
    monkeypatch.setattr('app.main.redis_client',UnavailableRedis())
    with pytest.raises(HTTPException) as error:
        health(ReadySession())
    assert error.value.status_code==503
    assert error.value.detail=='Service temporarily unavailable'
def test_membership_submission():
    r=client.post('/api/public/memberships',json={'name':'Test Member','email':'test@example.com','data':{'interest':'Web Development','class':'Bachelor','section':'A','stream':'Science'}})
    assert r.status_code==200 and r.json()['id'] and r.json()['status']=='new'

def create_selection_record(name, email, class_name, section, status):
    response=client.post('/api/public/memberships',json={
        'name':name,'email':email,
        'data':{'class':class_name,'section':section,'stream':'Science'},
    })
    assert response.status_code==200
    with SessionLocal() as session:
        record=session.scalar(select(Record).where(Record.public_id==response.json()['id']))
        record.status=status
        session.commit()

def check_selection(name, class_name, section):
    return client.post('/api/public/selection-check',json={
        'name':name,'class':class_name,'section':section,
    })

def test_selection_checker_matches_trimmed_case_insensitive_membership_data():
    create_selection_record('  aLeX Student  ','selection-selected@example.com',' Grade 11 ',' A ','approved')

    response=check_selection(' alex student ','grade 11','a')

    assert response.status_code==200
    assert response.json()=={
        'result':'selected',
        'message':'You are selected for the IT Club. Congratulations!',
    }
    assert response.headers['cache-control']=='private, no-store'

@pytest.mark.parametrize(('status','expected_result','expected_message'), [
    ('rejected','not_selected','You are not selected for the IT Club at this time.'),
    ('new','pending','Your selection result has not been published yet. Please check back later.'),
])
def test_selection_checker_reports_existing_application_status(status,expected_result,expected_message):
    email=f'selection-{status}@example.com'
    create_selection_record('Jordan Student',email,'Class 12','B',status)

    response=check_selection('Jordan Student','Class 12','B')

    assert response.status_code==200
    assert response.json()=={'result':expected_result,'message':expected_message}

def test_selection_checker_handles_missing_records_and_blank_fields():
    missing=check_selection('Unknown Student','Class 12','C')
    assert missing.status_code==200
    assert missing.json()=={
        'result':'not_found',
        'message':'No matching student record was found. Please check your details or contact the IT Club team.',
    }

    blank=check_selection('   ',' ','  ')
    assert blank.status_code==422
    assert blank.json()['detail']=='Please enter your name, class, and section.'

def test_selection_checker_is_rate_limited(monkeypatch):
    from app.main import selection_check_rate_limit
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    request=Request({'type':'http','headers':[],'client':('192.0.2.77',12345)})
    enforce=selection_check_rate_limit.dependency

    for _ in range(10):
        enforce(request)
    with pytest.raises(HTTPException) as error:
        enforce(request)
    assert error.value.status_code==429


def test_membership_rejects_invalid_stream():
    r=client.post('/api/public/memberships',json={'name':'Test Member','email':'invalid-stream@example.com','data':{'class':'Bachelor','section':'A','stream':'Commerce'}})
    assert r.status_code==422

def test_registration_requires_academic_details():
    r=client.post('/api/public/registrations',json={'name':'Test Member','email':'missing-fields@example.com','data':{'event':'Test Event'}})
    assert r.status_code==422

def test_admin_routes_require_authentication():
    assert client.get('/api/admin/overview').status_code==401
    assert client.get('/api/admin/records/membership').status_code==401

def test_admin_and_auth_responses_are_never_cached(monkeypatch):
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as isolated_client:
        unauthenticated=isolated_client.get('/api/admin/overview')
        assert unauthenticated.status_code==401
        assert unauthenticated.headers['cache-control']=='private, no-store'

        invalid_login=isolated_client.post('/api/auth/login',json={'username':'admin','password':'invalid-password'})
        assert invalid_login.status_code==401
        assert invalid_login.headers['cache-control']=='private, no-store'

        login=isolated_client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
        assert login.status_code==200
        assert login.headers['cache-control']=='private, no-store'

        overview=isolated_client.get('/api/admin/overview')
        assert overview.status_code==200
        assert overview.headers['cache-control']=='private, no-store'

def test_admin_login_and_csrf_protected_logout():
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200 and login.json()['authenticated'] is True
    assert client.get('/api/admin/overview').status_code==200
    assert client.post('/api/auth/logout').status_code==403
    csrf_token=client.cookies.get('itclub_csrf')
    assert csrf_token
    logout=client.post('/api/auth/logout',headers={'X-CSRF-Token':csrf_token,'Origin':'http://127.0.0.1:8080'})
    assert logout.status_code==200
    assert client.get('/api/auth/me').status_code==401


def test_admin_mutations_require_an_allowed_origin_even_with_csrf_token(monkeypatch):
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as isolated_client:
        login=isolated_client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
        assert login.status_code==200
        csrf_token=isolated_client.cookies.get('itclub_csrf')
        payload={'title':'Origin check','data':{}}

        forged_origin=isolated_client.post(
            '/api/admin/records/event',json=payload,
            headers={'X-CSRF-Token':csrf_token,'Origin':'https://attacker.example'},
        )
        missing_origin=isolated_client.post(
            '/api/admin/records/event',json=payload,headers={'X-CSRF-Token':csrf_token},
        )
        allowed_origin=isolated_client.post(
            '/api/admin/records/event',json=payload,
            headers={'X-CSRF-Token':csrf_token,'Origin':'http://127.0.0.1:8080'},
        )

        assert forged_origin.status_code==403
        assert missing_origin.status_code==403
        assert allowed_origin.status_code==200


def test_admin_login_prunes_expired_and_revoked_session_rows(monkeypatch):
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    expired_token_hash='e'*64
    revoked_token_hash='f'*64
    active_token_hash='a'*64
    now=datetime.now(timezone.utc)
    with SessionLocal() as session:
        session.add_all([
            AdminSession(token_hash=expired_token_hash,expires_at=now-timedelta(seconds=1),revoked=False),
            AdminSession(token_hash=revoked_token_hash,expires_at=now+timedelta(hours=1),revoked=True),
            AdminSession(token_hash=active_token_hash,expires_at=now+timedelta(hours=1),revoked=False),
        ])
        session.commit()

    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200

    with SessionLocal() as session:
        assert session.query(AdminSession).filter_by(token_hash=expired_token_hash).first() is None
        assert session.query(AdminSession).filter_by(token_hash=revoked_token_hash).first() is None
        assert session.query(AdminSession).filter_by(token_hash=active_token_hash).first() is not None


def test_public_events_only_expose_published_safe_fields():
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    csrf_token=client.cookies.get('itclub_csrf')
    headers={'X-CSRF-Token':csrf_token,'Origin':'http://127.0.0.1:8080'}
    published=client.post('/api/admin/records/event',json={'title':'Public event','data':{'date':'2027-01-18','description':'Open event','location':'Main Auditorium','registration_open':True,'email':'private@example.com'}},headers=headers)
    draft=client.post('/api/admin/records/event',json={'title':'Draft event','data':{'description':'Not public'}},headers=headers)
    assert published.status_code==200 and draft.status_code==200
    updated=client.patch(f"/api/admin/records/{draft.json()['id']}",json={'status':'draft'},headers=headers)
    assert updated.status_code==200
    response=client.get('/api/public/events')
    assert response.status_code==200
    events=response.json()
    event=next(item for item in events if item['id']==published.json()['reference'])
    assert event=={'id':published.json()['reference'],'title':'Public event','description':'Open event','date':'2027-01-18','location':'Main Auditorium','status':'published','registration_open':True}
    assert draft.json()['reference'] not in {item['id'] for item in events}
    assert client.get('/api/public/events?limit=0').status_code==422
    assert client.post('/api/auth/logout',headers=headers).status_code==200

def test_public_content_does_not_expose_unapproved_payload_fields():
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    headers={'X-CSRF-Token':client.cookies.get('itclub_csrf'),'Origin':'http://127.0.0.1:8080'}
    content=client.post('/api/admin/records/content',json={'title':'Homepage copy','data':{'slug':'home','title':'Welcome','summary':'Public announcement','private_key':'must not be public'}},headers=headers)
    assert content.status_code==200
    published=client.patch(f"/api/admin/records/{content.json()['id']}",json={'status':'published'},headers=headers)
    assert published.status_code==200
    response=client.get('/api/public/content/home')
    assert response.status_code==200
    assert response.json()=={'title':'Welcome','summary':'Public announcement'}

def test_admin_csv_export_neutralizes_spreadsheet_formulas():
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    submission=client.post('/api/public/contacts',json={'name':'=2+2','email':'csv-test@example.com','data':{'subject':'Export test'}})
    assert submission.status_code==200
    response=client.get('/api/admin/export/contact')
    assert response.status_code==200
    rows=list(csv.reader(io.StringIO(response.text)))
    exported=next(row for row in rows[1:] if row[4]=='csv-test@example.com')
    assert exported[3]=="'=2+2"

def test_login_rate_limit_returns_retry_after():
    request=Request({'type':'http','headers':[],'client':('192.0.2.1',12345)})
    enforce=login_rate_limit.dependency
    for _ in range(8):
        assert enforce(request) is None
    with pytest.raises(HTTPException) as error:
        enforce(request)
    assert error.value.status_code==429
    assert int(error.value.headers['Retry-After'])>0

def test_proxy_headers_rewrite_rate_limit_client_only_for_trusted_proxy(monkeypatch):
    from uvicorn.config import Config
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    trusted_proxy='10.20.0.5'
    monkeypatch.setenv('FORWARDED_ALLOW_IPS',trusted_proxy)
    assert Config('app.main:app').forwarded_allow_ips==trusted_proxy
    observed=[]

    async def record_client(scope,receive,send): observed.append(scope['client'][0])
    async def resolve_client(peer):
        scope={'type':'http','headers':[(b'x-forwarded-for',b'198.51.100.42')],'client':(peer,1234)}
        await ProxyHeadersMiddleware(record_client,trusted_hosts=trusted_proxy)(scope,None,None)

    asyncio.run(resolve_client(trusted_proxy))
    asyncio.run(resolve_client('203.0.113.8'))
    assert observed==['198.51.100.42','203.0.113.8']

def test_redis_rate_limit_is_shared_between_limiter_instances():
    class SharedRedis:
        def __init__(self): self.counts={}
        def eval(self,script,key_count,key,window_ms,limit,member):
            assert key_count==1 and 'ZREMRANGEBYSCORE' in script
            count=self.counts.get(key,0)
            if count>=int(limit): return 30
            self.counts[key]=count+1
            return 0
    shared_redis=SharedRedis()
    first_worker=RateLimiter(shared_redis)
    second_worker=RateLimiter(shared_redis)
    identity=('192.0.2.45','admin-login')
    assert first_worker.retry_after(identity,1,900) is None
    assert second_worker.retry_after(identity,1,900)==30

def test_redis_rate_limit_failure_fails_closed(monkeypatch):
    from redis.exceptions import RedisError
    from app.main import rate_limiter
    class UnavailableRedis:
        def eval(self,*args): raise RedisError('private Redis connection detail')
    monkeypatch.setattr(rate_limiter,'redis_backend',UnavailableRedis())
    request=Request({'type':'http','headers':[],'client':('192.0.2.55',12345)})
    with pytest.raises(HTTPException) as error:
        login_rate_limit.dependency(request)
    assert error.value.status_code==503
    assert error.value.detail=='Rate limiting is temporarily unavailable.'

def test_media_upload_rejects_mime_spoofed_content(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_DIR',str(tmp_path))
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    headers={'X-CSRF-Token':client.cookies.get('itclub_csrf'),'Origin':'http://127.0.0.1:8080'}
    response=client.post('/api/admin/media',files={'file':('payload.png',b'<html>not an image</html>','image/png')},headers=headers)
    assert response.status_code==415
    assert list(tmp_path.iterdir())==[]

def test_media_upload_rejects_files_over_limit_without_storing(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_DIR',str(tmp_path))
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    headers={'X-CSRF-Token':client.cookies.get('itclub_csrf'),'Origin':'http://127.0.0.1:8080'}
    oversized=b'\x89PNG\r\n\x1a\n'+b'x'*(5*1024*1024)
    response=client.post('/api/admin/media',files={'file':('oversized.png',oversized,'image/png')},headers=headers)
    assert response.status_code==413
    assert list(tmp_path.iterdir())==[]

def test_media_request_limit_rejects_chunked_body_before_receiving_rest():
    chunks=[b'x'*MAX_MEDIA_REQUEST_BYTES,b'y',b'unconsumed']
    receive_index=0
    sent=[]

    async def receive():
        nonlocal receive_index
        chunk=chunks[receive_index]
        receive_index+=1
        return {'type':'http.request','body':chunk,'more_body':receive_index<len(chunks)}

    async def send(message): sent.append(message)

    async def drain_request(scope,receive,send):
        while (message:=await receive()).get('more_body'):
            pass

    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST',
           'scheme':'http','path':'/api/admin/media','raw_path':b'/api/admin/media',
           'query_string':b'','headers':[],'client':('127.0.0.1',12345),'server':('127.0.0.1',8000)}
    asyncio.run(MediaRequestSizeLimitMiddleware(drain_request)(scope,receive,send))

    assert receive_index==2
    assert next(message['status'] for message in sent if message['type']=='http.response.start')==413
    assert b'Maximum upload size is 5 MB' in b''.join(
        message.get('body',b'') for message in sent if message['type']=='http.response.body'
    )

def test_media_request_limit_rejects_oversized_content_length_without_reading():
    sent=[]

    async def receive(): raise AssertionError('The oversized request body must not be read')
    async def send(message): sent.append(message)

    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST',
           'scheme':'http','path':'/api/admin/media','raw_path':b'/api/admin/media',
           'query_string':b'','headers':[(b'content-length',str(MAX_MEDIA_REQUEST_BYTES+1).encode())],
           'client':('127.0.0.1',12345),'server':('127.0.0.1',8000)}
    async def unused_app(scope,receive,send): raise AssertionError('The application must not receive oversized requests')
    asyncio.run(MediaRequestSizeLimitMiddleware(unused_app)(scope,receive,send))

    assert next(message['status'] for message in sent if message['type']=='http.response.start')==413

@pytest.mark.parametrize(('content_length_headers','expected_status'), [
    ([(b'content-length',b'not-a-number')],400),
    ([(b'content-length',b'0'),(b'content-length',b'100')],400),
    ([(b'content-length',b'9'*5000)],413),
])
def test_media_request_limit_validates_content_length_before_parsing(content_length_headers,expected_status):
    sent=[]

    async def receive(): raise AssertionError('Malformed request bodies must not be read')
    async def send(message): sent.append(message)
    async def unused_app(scope,receive,send): raise AssertionError('Malformed requests must not reach the application')

    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST',
           'scheme':'http','path':'/api/admin/media','raw_path':b'/api/admin/media',
           'query_string':b'','headers':content_length_headers,
           'client':('127.0.0.1',12345),'server':('127.0.0.1',8000)}
    asyncio.run(MediaRequestSizeLimitMiddleware(unused_app)(scope,receive,send))

    assert next(message['status'] for message in sent if message['type']=='http.response.start')==expected_status

def test_public_form_request_limit_rejects_oversized_content_length_before_parsing():
    sent=[]

    async def receive(): raise AssertionError('The oversized request body must not be read')
    async def send(message): sent.append(message)

    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST',
           'scheme':'http','path':'/api/public/contacts','raw_path':b'/api/public/contacts',
           'query_string':b'','headers':[(b'content-length',str(16*1024+1).encode())],
           'client':('127.0.0.1',12345),'server':('127.0.0.1',8000)}
    async def unused_app(scope,receive,send): raise AssertionError('The application must not receive oversized requests')
    asyncio.run(ApiRequestSizeLimitMiddleware(unused_app)(scope,receive,send))

    assert next(message['status'] for message in sent if message['type']=='http.response.start')==413

def test_public_form_request_limit_applies_to_api_requests():
    response=client.post('/api/public/contacts',content=b'x'*(16*1024+1),headers={'Content-Type':'application/json'})
    assert response.status_code==413
    assert response.json()['detail']=='Request body exceeds the allowed size'

def test_public_form_request_limit_rejects_chunked_body_before_receiving_rest():
    chunks=[b'x'*(16*1024),b'y',b'unconsumed']
    receive_index=0
    sent=[]

    async def receive():
        nonlocal receive_index
        chunk=chunks[receive_index]
        receive_index+=1
        return {'type':'http.request','body':chunk,'more_body':receive_index<len(chunks)}

    async def send(message): sent.append(message)

    async def drain_request(scope,receive,send):
        while (message:=await receive()).get('more_body'):
            pass

    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':'POST',
           'scheme':'http','path':'/api/public/contacts','raw_path':b'/api/public/contacts',
           'query_string':b'','headers':[],'client':('127.0.0.1',12345),'server':('127.0.0.1',8000)}
    asyncio.run(ApiRequestSizeLimitMiddleware(drain_request)(scope,receive,send))

    assert receive_index==2
    assert next(message['status'] for message in sent if message['type']=='http.response.start')==413

def test_media_download_requires_admin_and_is_private_attachment(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_DIR',str(tmp_path))
    filename='a'*32+'.png'
    image=b'\x89PNG\r\n\x1a\n'+b'valid test image bytes'
    (tmp_path/filename).write_bytes(image)

    with TestClient(app) as anonymous_client:
        assert anonymous_client.get(f'/api/admin/media/{filename}').status_code==401

    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    response=client.get(f'/api/admin/media/{filename}')
    assert response.status_code==200
    assert response.content==image
    assert response.headers['content-type']=='image/png'
    assert response.headers['content-disposition']==f'attachment; filename="{filename}"'
    assert response.headers['cache-control']=='private, no-store'
    assert response.headers['x-content-type-options']=='nosniff'

def test_media_download_rejects_untrusted_names(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_DIR',str(tmp_path))
    (tmp_path/'other-file.png').write_bytes(b'not an uploaded media object')
    (tmp_path/('a'*32+'.svg')).write_bytes(b'not an allowed media type')
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    for filename in ('../secret.png','other-file.png','a'*32+'.svg'):
        assert client.get(f'/api/admin/media/{filename}').status_code==404

@pytest.mark.parametrize(('setting','value','expected_message'),[
    ('COOKIE_SECURE','false','COOKIE_SECURE=true'),
    ('DATABASE_URL','sqlite:///./production.db','PostgreSQL'),
    ('DATABASE_URL','postgresql+psycopg://REPLACE_USER:password@db.example.org:5432/itclub','placeholder DATABASE_URL'),
    ('ADMIN_USERNAME','admin','ADMIN_USERNAME'),
    ('CORS_ORIGINS','http://club.example.org','HTTPS'),
    ('CORS_ORIGINS','https://192.168.1.10','private or reserved IP'),
    ('CORS_ORIGINS','https://club.example.org/admin','HTTPS origins'),
    ('REDIS_URL','','REDIS_URL'),
    ('REDIS_URL','redis://itclub:password@redis.itclub-production.net:6379/0','authenticated TLS REDIS_URL'),
    ('FORWARDED_ALLOW_IPS','*','explicit trusted proxy IPs or CIDRs'),
    ('FORWARDED_ALLOW_IPS','not-an-ip','only valid proxy IPs or CIDRs'),
    ('FORWARDED_ALLOW_IPS','0.0.0.0/0','cannot trust every address'),
])
def test_production_startup_rejects_development_configuration(setting,value,expected_message):
    environment=os.environ.copy()
    environment.update({
        'APP_ENV':'production',
        'APP_SECRET':'prod-secret-value-that-is-long-enough-1234567890',
        'ADMIN_USERNAME':'club-operator',
        'ADMIN_PASSWORD':'a-unique-production-password',
        'DATABASE_URL':'postgresql+psycopg://itclub:password@db.itclub-production.net:5432/itclub',
        'REDIS_URL':'rediss://itclub:password@redis.itclub-production.net:6379/0',
        'COOKIE_SECURE':'true',
        'CORS_ORIGINS':'https://club.itclub-production.net',
        'FORWARDED_ALLOW_IPS':'10.20.0.5,10.20.0.0/24',
    })
    environment[setting]=value
    result=subprocess.run(
        [sys.executable,'-c','import app.main'],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode!=0
    assert expected_message in result.stderr

def test_production_startup_disables_schema_docs_with_valid_configuration():
    environment=os.environ.copy()
    environment.update({
        'APP_ENV':'production',
        'APP_SECRET':'prod-secret-value-that-is-long-enough-1234567890',
        'ADMIN_USERNAME':'club-operator',
        'ADMIN_PASSWORD':'a-unique-production-password',
        'DATABASE_URL':'postgresql+psycopg://itclub:password@db.itclub-production.net:5432/itclub',
        'REDIS_URL':'rediss://itclub:password@redis.itclub-production.net:6379/0',
        'COOKIE_SECURE':'true',
        'CORS_ORIGINS':'https://club.itclub-production.net',
        'FORWARDED_ALLOW_IPS':'10.20.0.5,10.20.0.0/24',
    })
    result=subprocess.run(
        [sys.executable,'-c','from app.main import app; assert app.docs_url is None and app.redoc_url is None and app.openapi_url is None'],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode==0, result.stderr
