import os
os.environ.setdefault('APP_SECRET','test-secret-key-that-is-long-enough-123456789')
os.environ.setdefault('ADMIN_PASSWORD','test-password-that-is-long-enough')
os.environ.setdefault('DATABASE_URL','sqlite:///./test_itclub.db')
from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
def test_health():
    r=client.get('/api/health'); assert r.status_code==200 and r.json()['status']=='ok'
def test_membership_submission():
    r=client.post('/api/public/memberships',json={'name':'Test Member','email':'test@example.com','data':{'interest':'Web Development','class':'Bachelor','section':'A','stream':'Science'}})
    assert r.status_code==200 and r.json()['id'] and r.json()['status']=='new'
def test_donation_requires_minimum():
    r=client.post('/api/public/donations',json={'name':'Supporter','email':'support@example.com','data':{'amount':10}})
    assert r.status_code==422


def test_membership_rejects_invalid_stream():
    r=client.post('/api/public/memberships',json={'name':'Test Member','email':'invalid-stream@example.com','data':{'class':'Bachelor','section':'A','stream':'Commerce'}})
    assert r.status_code==422

def test_registration_requires_academic_details():
    r=client.post('/api/public/registrations',json={'name':'Test Member','email':'missing-fields@example.com','data':{'event':'Test Event'}})
    assert r.status_code==422
