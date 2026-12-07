from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient

from app.prototype.api import app
from app.prototype.auth import digest, password_hash
from app.prototype.config import cfg
from app.prototype.models import DB, BonusAccount, Document, Job, Session, User, now
from app.prototype.worker import run_one
from .helpers import TestAI, signup

DRAFT = {'topic': 'Резервное копирование учебных данных', 'anonymized': True, 'pages': 7}


def test_guest_plan_private_until_authenticated_claim(client, monkeypatch):
    monkeypatch.setattr(cfg, 'MOCK_PAYMENTS', True)
    r = client.post('/api/v1/guest-plans', json=DRAFT)
    assert r.status_code == 202, r.text
    id = r.json()['document_id']
    guest = '/api/v1/guest-plans/'+id
    owned = '/api/v1/documents/'+id
    assert client.get(guest).json()['state'] == 'planning'
    assert client.post(guest+'/claim').status_code == 401
    assert client.post(owned+'/orders', json={}).status_code == 401
    with TestClient(app, base_url=str(client.base_url), headers={'X-Prototype-Key': cfg.PROTOTYPE_KEY}) as stranger:
        assert stranger.get(guest).status_code == 404
    assert run_one(TestAI())
    assert client.get(guest).json()['plan']['chapters']
    signup(client)
    assert client.get(owned).status_code == 404
    assert client.post(guest+'/claim').status_code == 200
    assert client.post(guest+'/claim').status_code == 200
    assert client.get(guest).status_code == 404
    assert client.get(owned).json()['state'] == 'plan_ready'
    approval = client.post(owned+'/approve').json()['approval_hash']
    order = client.post(owned+'/orders', json={'method':'cash', 'approval_hash':approval})
    assert order.status_code == 202 and order.json()['cash_charged'] is False


def test_admin_role_is_server_owned_and_metrics_exclude_mock_revenue(client, monkeypatch):
    assert client.get('/api/v1/admin/overview').status_code == 401
    monkeypatch.setattr(cfg, 'MOCK_EMAIL', True)
    monkeypatch.setattr(cfg, 'APP_ENV', 'development')
    monkeypatch.setattr('app.prototype.admin.provider_key_usage', lambda: (0.12, 4.88))
    password = 'local-tests-password'
    r = client.post('/api/v1/auth/register', json={'email':'gostdoc-check@example.org','password':password,'name':'admin'})
    assert r.status_code == 201 and r.json()['verified'] and not r.json()['is_admin']
    assert client.post('/api/v1/auth/login', json={'email':'gostdoc-check@example.org','password':password}).status_code == 200
    for route in ('overview','traffic','accounts'):
        assert client.get('/api/v1/admin/'+route).status_code == 403
    with DB.begin() as db:
        db.add(User(email='private-admin@example.org', password=password_hash(password), verified=True, is_admin=True))
    assert client.post('/api/v1/auth/login', json={'email':'private-admin@example.org','password':password}).status_code == 200
    response = client.get('/api/v1/admin/overview')
    assert response.status_code == 200, response.text
    metrics = response.json()
    assert metrics['users'] == 2
    assert metrics['verified_test_revenue_kopecks'] == 0
    assert metrics['provider_spend_usd'] == 0.12 and metrics['provider_key_remaining_usd'] == 4.88
    for period,length in [('hour',12),('day',24),('week',7),('month',30)]:
        points = client.get('/api/v1/admin/traffic',params={'period':period}).json()['points']
        assert len(points) == length and sum(point['requests'] for point in points) >= 3
    with DB.begin() as db:
        db.add_all(User(email=f'page-{i}@example.org', password='unused', verified=True) for i in range(9))
    first = client.get('/api/v1/admin/accounts').json()
    last = client.get('/api/v1/admin/accounts',params={'page':2}).json()
    assert first['total'] == 11 and first['pages'] == 2
    assert len(first['items']) == 10 and len(last['items']) == 1
    assert last['items'][0]['email'] not in {item['email'] for item in first['items']}
    assert all('password' not in user for user in first['items'])


@pytest.mark.parametrize('count', [10,30])
def test_checkout_burst_is_bounded_by_ai_admission(client, monkeypatch, count):
    from app.prototype.catalog import budget
    from app.prototype.schemas import Draft
    monkeypatch.setattr(cfg, 'MOCK_PAYMENTS', True)
    monkeypatch.setattr(cfg, 'DAILY_TOKENS', 160000)
    password = 'local-burst-test-password'
    encoded = password_hash(password)
    settings = Draft.model_validate(DRAFT).model_dump()
    plan = TestAI().generate('', [], 'plan')[0]
    entries = []
    with DB.begin() as db:
        for index in range(count):
            user = User(email=f'burst-{index}@example.org', password=encoded, verified=True)
            db.add(user); db.flush()
            db.add(BonusAccount(user_id=user.id))
            doc = Document(user_id=user.id, topic=settings['topic'], doc_type='abstract',
                           state='approved', settings=settings, plan=plan, approved_plan=plan,
                           approval_hash='a'*64)
            db.add(doc); db.flush()
            token, csrf = token_urlsafe(32), token_urlsafe(32)
            db.add(Session(id=digest(token),user_id=user.id,csrf=csrf,expires=now()+3600))
            entries.append((token,csrf,doc.id))

    def checkout(entry):
        token, csrf, id = entry
        with TestClient(app, base_url=str(client.base_url), headers={'X-Prototype-Key':cfg.PROTOTYPE_KEY},
                        cookies={'gd_session':token}) as browser:
            return browser.post('/api/v1/documents/'+id+'/orders',
                                headers={'X-CSRF-Token':csrf},
                                json={'method':'cash','approval_hash':'a'*64})

    started = monotonic()
    with ThreadPoolExecutor(max_workers=count) as pool:
        results = list(pool.map(checkout,entries))
    admitted = 160000 // budget('abstract',7)
    print(f'{count} parallel requests: {admitted} accepted, {count-admitted} quota responses, {monotonic()-started:.2f}s')
    assert sum(r.status_code == 202 for r in results) == admitted
    assert all(r.status_code == 202 or (r.status_code == 429 and r.json()['detail'] == 'daily_ai_budget_reserved') for r in results)
    with DB() as db:
        assert db.query(Job).filter_by(kind='document').count() == admitted
