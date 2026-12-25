import atexit
import asyncio
import csv
import io
import os
import subprocess
import sys
import tempfile
import zlib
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
PROJECT_ROOT=Path(__file__).resolve().parents[2]
test_database_directory = tempfile.TemporaryDirectory(prefix='itclub-tests-')
test_database_path = Path(test_database_directory.name) / 'test_itclub.db'
os.environ['DATABASE_URL']=f"sqlite:///{test_database_path.as_posix()}"
os.environ['COOKIE_SECURE']='false'
from fastapi.testclient import TestClient
from app.main import AdminSession, ApiRequestSizeLimitMiddleware, Base, MAX_MEDIA_REQUEST_BYTES, Record, SessionLocal, app, engine, login_rate_limit, MediaRequestSizeLimitMiddleware, RateLimiter

@pytest.fixture(autouse=True)
def isolate_api_rate_limit_state(monkeypatch):
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())

def cleanup_test_database():
    engine.dispose()
    test_database_directory.cleanup()

atexit.register(cleanup_test_database)
Base.metadata.create_all(engine)
client=TestClient(app)
def test_api_root_serves_the_canonical_homepage():
    response=client.get('/')

    assert response.status_code==200
    assert response.headers['content-type'].startswith('text/html')
    assert response.content==(PROJECT_ROOT/'index.html').read_bytes()

def test_public_site_routes_preserve_api_docs_and_hide_private_paths():
    events=client.get('/events.html')
    assert events.status_code==200 and b'<title>Events' in events.content

    logo=client.get('/assets/logo.png')
    assert logo.status_code==200 and logo.headers['content-type']=='image/png'
    assert client.get('/footer.js').status_code==200
    assert client.get('/footer.css').status_code==200
    assert client.get('/assets/not-found.css').status_code==404

    fallback=client.get('/clubs/future')
    assert fallback.status_code==200 and fallback.content==(PROJECT_ROOT/'index.html').read_bytes()

    admin=client.get('/admin/')
    assert admin.status_code==200 and b'Admin Console' in admin.content

    assert client.get('/api/health').json()['status']=='ok'
    assert client.get('/docs').status_code==200
    assert client.get('/api/unknown').status_code==404
    assert client.get('/backend/app/main.py').status_code==404

def test_health():
    r=client.get('/api/health'); assert r.status_code==200 and r.json()['status']=='ok'

def test_native_ghost_terminal_launcher_is_disabled_in_test_environment():
    assert client.post('/api/local/ghost-terminal').status_code==404
    response=client.post('/api/local/ghost-terminal',json={'session_id':'test-session'})
    assert response.status_code==404
    assert response.json()=={'detail':'Local desktop launcher is disabled.'}
    assert client.get('/api/local/ghost-terminal/csrf').status_code==404
    assert client.post('/api/local/ghost-terminal/stop').status_code==404
    stop=client.post('/api/local/ghost-terminal/stop',json={'session_id':'test-session'})
    assert stop.status_code==404

def test_local_ghost_terminal_csrf_bootstrap_supports_owned_start_and_stop(monkeypatch):
    from app import main
    origin='http://127.0.0.1:8080'
    monkeypatch.setattr(main,'APP_ENV','development')
    monkeypatch.setattr(main,'cors_origins',[origin])
    monkeypatch.setattr(main,'COOKIE_SECURE',False)
    monkeypatch.setattr(main,'launch_local_ghost_terminal',lambda request,app_env,origins,session_id:{'status':'started','session_id':session_id})
    monkeypatch.setattr(main,'stop_local_ghost_terminal',lambda request,app_env,origins,session_id:{'status':'stopped','session_id':session_id})

    with TestClient(app,client=('127.0.0.1',12345)) as development_client:
        first=development_client.get('/api/local/ghost-terminal/csrf',headers={'origin':origin})
        second=development_client.get('/api/local/ghost-terminal/csrf',headers={'origin':origin})
        token=first.json()['csrf_token']
        assert first.status_code==200
        assert first.headers['cache-control']=='no-store'
        assert second.json()['csrf_token']==token

        headers={'origin':origin,'X-CSRF-Token':token}
        start=development_client.post('/api/local/ghost-terminal',json={'session_id':'browser-a'},headers=headers)
        bad_start=development_client.post('/api/local/ghost-terminal',json={'session_id':'browser-b'},headers={'origin':origin,'X-CSRF-Token':'wrong-token'})
        stop=development_client.post('/api/local/ghost-terminal/stop',json={'session_id':'browser-a'},headers=headers)

    assert start.status_code==200 and start.json()['status']=='started'
    assert bad_start.status_code==403
    assert stop.status_code==200 and stop.json()['status']=='stopped'

def test_ghost_terminal_websocket_streams_bounded_fictional_demo_events(monkeypatch):
    from app import ghost_terminal_session
    monkeypatch.setattr(ghost_terminal_session,'EVENT_DELAY_SECONDS',0)
    expected_count=len(ghost_terminal_session.DEMO_EVENTS)

    with client.websocket_connect(
        '/api/local/ghost-terminal/session',
        headers={'origin':'http://127.0.0.1:8080'},
    ) as websocket:
        websocket.send_json({'command':'print this arbitrary input'})
        events=[websocket.receive_json() for _ in range(expected_count)]

    assert events[0]=={'type':'status','text':'SERVER DEMO CONNECTED · SIMULATION ONLY'}
    assert events[-1]=={'type':'complete','text':'DEMO STREAM COMPLETE · NO PROCESS WAS STARTED'}
    assert sum(event['type']=='line' for event in events)==8
    assert all(len(event.get('text',''))<=180 for event in events)
    assert all('command' not in event for event in events)
    assert ghost_terminal_session._active_sessions==0

def test_ghost_terminal_websocket_rejects_unapproved_origin():
    from fastapi.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect(
            '/api/local/ghost-terminal/session',
            headers={'origin':'https://attacker.example'},
        ):
            pass

    assert error.value.code==1008

def test_ghost_terminal_websocket_allows_ephemeral_loopback_origin_only_in_development():
    from app.ghost_terminal_session import _allowed_origin

    assert _allowed_origin('http://127.0.0.1:18765',[],True) is True
    assert _allowed_origin('http://localhost:18765',[],True) is True
    assert _allowed_origin('http://attacker.example:18765',[],True) is False
    assert _allowed_origin('http://127.0.0.1:18765',[],False) is False

def test_ghost_terminal_websocket_releases_session_when_client_disconnects(monkeypatch):
    from app import ghost_terminal_session
    monkeypatch.setattr(ghost_terminal_session,'EVENT_DELAY_SECONDS',0.05)

    with client.websocket_connect(
        '/api/local/ghost-terminal/session',
        headers={'origin':'http://127.0.0.1:8080'},
    ) as websocket:
        assert websocket.receive_json()['type']=='status'

    assert ghost_terminal_session._active_sessions==0

def test_ghost_terminal_websocket_rejects_sessions_when_at_capacity(monkeypatch):
    from app import ghost_terminal_session
    from fastapi.websockets import WebSocketDisconnect
    monkeypatch.setattr(ghost_terminal_session,'MAX_ACTIVE_SESSIONS',0)

    with pytest.raises(WebSocketDisconnect) as error:
        with client.websocket_connect(
            '/api/local/ghost-terminal/session',
            headers={'origin':'http://127.0.0.1:8080'},
        ):
            pass

    assert error.value.code==1013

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
    return response.json()['id']

def check_selection(reference):
    return client.post('/api/public/selection-check',json={'reference':reference})

def test_selection_checker_matches_trimmed_case_insensitive_membership_data():
    reference=create_selection_record('  aLeX Student  ','selection-selected@example.com',' Grade 11 ',' A ','approved')

    response=check_selection(reference)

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
    reference=create_selection_record('Jordan Student',email,'Class 12','B',status)

    response=check_selection(reference)

    assert response.status_code==200
    assert response.json()=={'result':expected_result,'message':expected_message}

def test_selection_checker_handles_missing_records_and_blank_fields():
    missing=check_selection('A'*32)
    assert missing.status_code==200
    assert missing.json()=={
        'result':'not_found',
        'message':'No matching application was found. Check your reference or contact the IT Club team.',
    }

    blank=client.post('/api/public/selection-check',json={'reference':' '})
    assert blank.status_code==422

def test_membership_reference_has_128_bits_and_selection_check_does_not_accept_personal_identifiers():
    reference=create_selection_record('Private Student','selection-private@example.com','Class 12','B','selected')

    assert len(reference)==32
    assert all(character in '0123456789ABCDEF' for character in reference)
    personal_data=client.post('/api/public/selection-check',json={
        'name':'Private Student','class':'Class 12','section':'B',
    })
    assert personal_data.status_code==422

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

def test_media_upload_rejects_truncated_image_even_when_extension_mime_and_magic_match(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_DIR',str(tmp_path))
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    headers={'X-CSRF-Token':client.cookies.get('itclub_csrf'),'Origin':'http://127.0.0.1:8080'}
    response=client.post('/api/admin/media',files={'file':('payload.png',b'\x89PNG\r\n\x1a\nnot-a-complete-png','image/png')},headers=headers)
    assert response.status_code==415
    assert list(tmp_path.iterdir())==[]

def tiny_png():
    def chunk(name,payload):
        return len(payload).to_bytes(4,'big')+name+payload+(zlib.crc32(name+payload)&0xffffffff).to_bytes(4,'big')
    header=(1).to_bytes(4,'big')+(1).to_bytes(4,'big')+bytes((8,2,0,0,0))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(b'\x00\xff\x00\x00'))+chunk(b'IEND',b'')

def test_media_upload_accepts_only_matching_valid_image_extensions_and_keeps_upload_private(tmp_path,monkeypatch):
    monkeypatch.setenv('MEDIA_DIR',str(tmp_path))
    login=client.post('/api/auth/login',json={'username':'admin','password':'test-password-that-is-long-enough'})
    assert login.status_code==200
    headers={'X-CSRF-Token':client.cookies.get('itclub_csrf'),'Origin':'http://127.0.0.1:8080'}
    valid=tiny_png()
    mismatch=client.post('/api/admin/media',files={'file':('payload.jpg',valid,'image/png')},headers=headers)
    assert mismatch.status_code==415
    assert list(tmp_path.iterdir())==[]

    uploaded=client.post('/api/admin/media',files={'file':('payload.png',valid,'image/png')},headers=headers)
    assert uploaded.status_code==200
    filename=uploaded.json()['filename']
    assert filename.endswith('.png') and len(filename)==36
    assert (tmp_path/filename).read_bytes()==valid
    download=client.get(f'/api/admin/media/{filename}')
    assert download.status_code==200
    assert download.headers['content-type']=='image/png'
    assert 'attachment' in download.headers['content-disposition']
    assert download.headers['x-content-type-options']=='nosniff'

def test_security_headers_include_csp_without_inline_script_exceptions():
    response=client.get('/')

    assert response.status_code==200
    policy=response.headers['content-security-policy']
    assert "default-src 'self'" in policy
    assert "object-src 'none'" in policy
    assert "frame-ancestors 'none'" in policy
    assert "'unsafe-inline'" not in policy
    assert "'unsafe-eval'" not in policy

def test_static_allowlist_rejects_hidden_files_and_source_maps():
    from app.main import public_site_file
    assert public_site_file('assets/.DS_Store') is None
    assert public_site_file('assets/bundle.js.map') is None
    assert public_site_file('backend/app/main.py') is None

def test_removed_terminal_page_is_not_publicly_served():
    from app.main import public_site_file
    assert public_site_file('terminal.html') is None
    assert client.get('/terminal.html').status_code==404

def test_validation_errors_do_not_echo_rejected_credentials():
    sentinel='SensitivePasswordValue-Do-Not-Echo-'+('X'*260)
    response=client.post('/api/auth/login',json={'username':'admin','password':sentinel})
    assert response.status_code==422
    assert sentinel not in response.text
    assert response.json()=={'detail':'Request validation failed.'}

def test_submission_validation_does_not_echo_user_controlled_field_names():
    sentinel='private-field-name-do-not-reflect'
    response=client.post('/api/public/contacts',json={
        'name':'Contact Person','email':'contact@example.com','data':{sentinel:'X'*5001},
    })
    assert response.status_code==422
    assert sentinel not in response.text

def test_sandbox_runner_has_a_separate_evaluation_policy_and_is_frame_restricted():
    response=client.get('/code-runner.html')
    assert response.status_code==200
    policy=response.headers['content-security-policy']
    assert "'unsafe-eval'" in policy
    assert "'unsafe-inline'" not in policy
    assert "frame-ancestors 'self'" in policy
    assert response.headers['x-frame-options']=='SAMEORIGIN'
    assert b'<script src="/code-runner.js" defer></script>' in response.content

def test_global_api_rate_limit_applies_to_general_api_routes(monkeypatch):
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    monkeypatch.setattr('app.main.API_RATE_LIMIT',1)
    with TestClient(app) as limited_client:
        assert limited_client.get('/api/health').status_code==200
        response=limited_client.get('/api/health')
    assert response.status_code==429
    assert response.headers['retry-after']

def test_failed_login_attempts_are_throttled_per_hashed_username_across_client_ips():
    username='distributed-guess-target'
    for attempt in range(20):
        with TestClient(app,client=(f'198.51.100.{attempt+1}',12345)) as remote_client:
            response=remote_client.post('/api/auth/login',json={'username':username,'password':'wrong-password'})
        assert response.status_code==401
    with TestClient(app,client=('198.51.100.99',12345)) as remote_client:
        blocked=remote_client.post('/api/auth/login',json={'username':username,'password':'wrong-password'})
    assert blocked.status_code==429
    assert blocked.headers['retry-after']

def test_new_admin_account_uses_argon2id_password_hash(monkeypatch):
    from app.main import RbacAccount
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as super_client:
        assert login_with(super_client,'admin','test-password-that-is-long-enough').status_code==200
        created=create_account(super_client,'argon-account','admin','Argon-account-password-123!')
        assert created.status_code==201
        with SessionLocal() as session:
            account=session.scalar(select(RbacAccount).where(RbacAccount.username=='argon-account'))
            assert account.password_digest.startswith('$argon2id$')

def test_successful_legacy_pbkdf2_account_login_migrates_hash_to_argon2id():
    from app.main import RbacAccount,legacy_password_hash
    password='Legacy-account-password-123!'
    salt=b'legacy-salt-1234'
    with SessionLocal() as session:
        session.add(RbacAccount(username='legacy-migrate',role='admin',password_salt=salt.hex(),
                                password_digest=legacy_password_hash(password,salt),active=True,
                                permissions=['records:read'],created_by='admin'))
        session.commit()

    response=client.post('/api/auth/login',json={'username':'legacy-migrate','password':password})
    assert response.status_code==200
    with SessionLocal() as session:
        account=session.scalar(select(RbacAccount).where(RbacAccount.username=='legacy-migrate'))
        assert account.password_digest.startswith('$argon2id$')
        assert account.password_salt==''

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
    ('APP_SECRET','a'*64,'64+ diverse hexadecimal characters'),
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
        'APP_SECRET':'0123456789abcdef'*4,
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
        'APP_SECRET':'0123456789abcdef'*4,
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

def login_with(client_instance,username,password):
    return client_instance.post('/api/auth/login',json={'username':username,'password':password})

def csrf_headers(client_instance):
    return {'X-CSRF-Token':client_instance.cookies.get('itclub_csrf'),'Origin':'http://127.0.0.1:8080'}

def create_account(client_instance,username,role,password='Member-or-admin-passphrase-12!'):
    return client_instance.post('/api/super-admin/accounts',json={
        'username':username,'password':password,'role':role,
    },headers=csrf_headers(client_instance))

def test_super_admin_controls_accounts_permissions_audit_and_admin_view(monkeypatch):
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as super_client:
        assert login_with(super_client,'admin','test-password-that-is-long-enough').status_code==200
        created=create_account(super_client,'ops-admin','admin','Admin-account-passphrase-12!')
        assert created.status_code==201
        admin=created.json()
        assert admin['role']=='admin' and admin['active'] is True
        assert 'events:create' in admin['permissions']
        assert 'team:manage' not in admin['permissions']
        assert 'submissions:moderate' in admin['permissions']

        with TestClient(app) as admin_client:
            assert login_with(admin_client,'ops-admin','Admin-account-passphrase-12!').status_code==200
            profile=admin_client.get('/api/auth/me').json()
            assert profile['role']=='admin' and profile['is_super_admin'] is False
            event=admin_client.post('/api/admin/records/event',json={'title':'Admin event','data':{}},headers=csrf_headers(admin_client))
            assert event.status_code==200
            assert admin_client.get('/api/admin/records/team').status_code==403
            assert admin_client.post('/api/admin/records/team',json={'title':'Forbidden team edit','data':{}},headers=csrf_headers(admin_client)).status_code==403
            assert admin_client.get('/api/super-admin/accounts').status_code==403
            assert admin_client.get('/api/super-admin/audit').status_code==403
            assert admin_client.get('/api/admin/audit').status_code==403
            assert admin_client.delete(f"/api/admin/records/{event.json()['id']}",headers=csrf_headers(admin_client)).status_code==403
            assert admin_client.patch(f"/api/admin/records/{event.json()['id']}",json={'status':'completed'},headers=csrf_headers(admin_client)).status_code==200
            content=admin_client.post('/api/admin/records/content',json={'title':'Admin draft','data':{'slug':'admin-draft'}},headers=csrf_headers(admin_client))
            assert content.status_code==200 and content.json()['status']=='draft'
            assert admin_client.patch(f"/api/admin/records/{content.json()['id']}",json={'status':'published'},headers=csrf_headers(admin_client)).status_code==403
            custom=super_client.patch(f"/api/super-admin/accounts/{admin['id']}",json={
                'permissions':admin['permissions']+['content:publish','events:delete'],
            },headers=csrf_headers(super_client))
            assert custom.status_code==200
            assert admin_client.patch(f"/api/admin/records/{content.json()['id']}",json={'status':'published'},headers=csrf_headers(admin_client)).status_code==200
            assert admin_client.delete(f"/api/admin/records/{event.json()['id']}",headers=csrf_headers(admin_client)).status_code==200

        audit=super_client.get('/api/super-admin/audit')
        assert audit.status_code==200
        assert any(row['action']=='create' and row['resource']=='account' for row in audit.json())

        view_as=super_client.post(f"/api/super-admin/impersonate/{admin['id']}",headers=csrf_headers(super_client))
        assert view_as.status_code==200
        assert view_as.json()['is_super_admin'] is True
        assert view_as.json()['acting_as']['username']=='ops-admin'
        assert super_client.get('/api/admin/records/team').status_code==200
        stopped=super_client.delete('/api/super-admin/impersonate',headers=csrf_headers(super_client))
        assert stopped.status_code==200
        assert super_client.get('/api/auth/me').json()['acting_as'] is None

def test_member_access_is_bounded_and_member_drafts_are_owner_scoped(monkeypatch):
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as super_client:
        assert login_with(super_client,'admin','test-password-that-is-long-enough').status_code==200
        member=create_account(super_client,'student-member','member','Member-account-passphrase-12!')
        assert member.status_code==201
        assert member.json()['permissions']==['workspace:read']
        invalid_dependency=super_client.patch(f"/api/super-admin/accounts/{member.json()['id']}",json={
            'permissions':['workspace:read','drafts:create'],
        },headers=csrf_headers(super_client))
        assert invalid_dependency.status_code==422
        upgraded=super_client.patch(f"/api/super-admin/accounts/{member.json()['id']}",json={
            'permissions':['workspace:read','drafts:read','drafts:create','drafts:update'],
        },headers=csrf_headers(super_client))
        assert upgraded.status_code==200
        other=create_account(super_client,'another-member','member','Another-member-passphrase-12!')
        assert other.status_code==201
        other_grants=super_client.patch(f"/api/super-admin/accounts/{other.json()['id']}",json={
            'permissions':['workspace:read','drafts:read','drafts:create','drafts:update'],
        },headers=csrf_headers(super_client))
        assert other_grants.status_code==200

        with TestClient(app) as member_client:
            assert login_with(member_client,'student-member','Member-account-passphrase-12!').status_code==200
            assert member_client.get('/api/admin/overview').status_code==403
            assert member_client.get('/api/admin/records/membership').status_code==403
            assert member_client.get('/api/super-admin/accounts').status_code==403
            assert member_client.get('/api/member/workspace').status_code==200
            draft=member_client.post('/api/member/drafts',json={'title':'My draft','data':{'summary':'Private draft'}},headers=csrf_headers(member_client))
            assert draft.status_code==201
            assert member_client.get('/api/member/drafts').json()[0]['id']==draft.json()['id']

        with TestClient(app) as other_client:
            assert login_with(other_client,'another-member','Another-member-passphrase-12!').status_code==200
            denied=other_client.patch(f"/api/member/drafts/{draft.json()['id']}",json={'title':'Changed','data':{}},headers=csrf_headers(other_client))
            assert denied.status_code==404

def test_member_cannot_receive_permissions_outside_member_allowlist(monkeypatch):
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as super_client:
        assert login_with(super_client,'admin','test-password-that-is-long-enough').status_code==200
        member=create_account(super_client,'bounded-member','member','Bounded-member-passphrase-12!')
        assert member.status_code==201
        invalid=super_client.patch(f"/api/super-admin/accounts/{member.json()['id']}",json={
            'permissions':['team:manage','users:manage','events:delete'],
        },headers=csrf_headers(super_client))
        assert invalid.status_code==422
        assert super_client.get('/api/super-admin/audit').status_code==200

def test_password_reset_revokes_account_sessions_and_audits_without_secrets(monkeypatch):
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as super_client:
        assert login_with(super_client,'admin','test-password-that-is-long-enough').status_code==200
        account=create_account(super_client,'resettable-admin','admin','Old-account-passphrase-12!')
        assert account.status_code==201
        with TestClient(app) as account_client:
            assert login_with(account_client,'resettable-admin','Old-account-passphrase-12!').status_code==200
            reset=super_client.post(f"/api/super-admin/accounts/{account.json()['id']}/reset-password",json={
                'password':'New-account-passphrase-123!',
            },headers=csrf_headers(super_client))
            assert reset.status_code==200
            assert account_client.get('/api/auth/me').status_code==401
            assert login_with(account_client,'resettable-admin','Old-account-passphrase-12!').status_code==401
            assert login_with(account_client,'resettable-admin','New-account-passphrase-123!').status_code==200
            suspended=super_client.patch(f"/api/super-admin/accounts/{account.json()['id']}",json={'active':False},headers=csrf_headers(super_client))
            assert suspended.status_code==200
            assert account_client.get('/api/auth/me').status_code==401
        audit=super_client.get('/api/super-admin/audit').json()
        password_events=[row for row in audit if row['action']=='reset_password']
        assert password_events and 'New-account-passphrase-123!' not in str(password_events)

def test_invalid_unicode_username_is_rejected_without_internal_error(monkeypatch):
    from app.main import RateLimiter
    monkeypatch.setattr('app.main.rate_limiter',RateLimiter())
    with TestClient(app) as isolated_client:
        response=login_with(isolated_client,'管理者','incorrect-password-123!')
    assert response.status_code==401
    assert response.json()=={'detail':'Invalid username or password'}

def test_rbac_migration_preserves_existing_admin_sessions():
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text
    with tempfile.TemporaryDirectory(prefix='rbac-migration-',dir=PROJECT_ROOT/'backend') as temporary_directory:
        database_path=Path(temporary_directory)/'legacy.sqlite'
        migration_engine=create_engine(f"sqlite:///{database_path.as_posix()}")
        try:
            with migration_engine.begin() as connection:
                connection.execute(text('CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)'))
                connection.execute(text("INSERT INTO alembic_version (version_num) VALUES ('0001_initial')"))
                connection.execute(text('CREATE TABLE admin_sessions (id INTEGER PRIMARY KEY, token_hash VARCHAR(64) NOT NULL UNIQUE, expires_at DATETIME NOT NULL, revoked BOOLEAN NOT NULL)'))
                connection.execute(text("INSERT INTO admin_sessions (id,token_hash,expires_at,revoked) VALUES (1,:token,'2027-01-01 00:00:00',0)"),{'token':'a'*64})
            previous_url=os.environ.get('DATABASE_URL')
            os.environ['DATABASE_URL']=f"sqlite:///{database_path.as_posix()}"
            try:
                config=Config(str(PROJECT_ROOT/'backend'/'alembic.ini'))
                command.upgrade(config,'head')
            finally:
                if previous_url is None: os.environ.pop('DATABASE_URL',None)
                else: os.environ['DATABASE_URL']=previous_url
            inspector=inspect(migration_engine)
            assert {'rbac_accounts','member_drafts'}<=set(inspector.get_table_names())
            assert 'account_id' in {column['name'] for column in inspector.get_columns('admin_sessions')}
            with migration_engine.connect() as connection:
                session=connection.execute(text('SELECT token_hash,account_id FROM admin_sessions WHERE id=1')).one()
            assert session.token_hash=='a'*64 and session.account_id is None
        finally:
            migration_engine.dispose()
