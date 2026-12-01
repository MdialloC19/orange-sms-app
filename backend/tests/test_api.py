from datetime import timedelta
import secrets
from unittest.mock import AsyncMock

import jwt
from bson import ObjectId
import pytest
from fastapi import HTTPException
from pymongo import MongoClient

from app.core import security
from app.core.config import settings
from app.services.orange_api import orange_sms_service
from conftest import login, signup


def test_signup_login_and_current_user(client):
    user = signup(client)
    headers = login(client)
    response = client.get('/api/v1/auth/me', headers=headers)
    assert response.status_code == 200
    assert response.json()['id'] == user['id']
    assert response.json()['email'] == 'alice@example.com'
    assert 'hashed_password' not in response.json()


def test_invalid_token_does_not_create_shared_test_account(client):
    response = client.get('/api/v1/contacts/', headers={'Authorization': 'Bearer invalid'})
    assert response.status_code == 401
    assert response.headers['www-authenticate'] == 'Bearer'
    with MongoClient(settings.MONGODB_URL.get_secret_value()) as mongo:
        assert mongo[settings.MONGODB_DB_NAME].users.count_documents({}) == 0


def test_missing_token_is_rejected(client):
    assert client.get('/api/v1/auth/me').status_code == 401


@pytest.mark.parametrize('payload', [
    {'sub': str(ObjectId())},
    {'exp': 1, 'sub': str(ObjectId())},
    {'exp': 4102444800, 'sub': 'not-an-object-id'},
    {'exp': 4102444800},
])
def test_invalid_claims_are_rejected(client, payload):
    token = jwt.encode(payload, settings.SECRET_KEY.get_secret_value(), algorithm='HS256')
    assert client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_bad_signature_unknown_user_and_expiry(client):
    user = signup(client)
    tokens = [
        jwt.encode({'sub': user['id'], 'exp': 4102444800}, secrets.token_urlsafe(32), algorithm='HS256'),
        security.create_access_token(str(ObjectId())),
        security.create_access_token(user['id'], timedelta(seconds=-1)),
    ]
    for token in tokens:
        assert client.get('/api/v1/auth/me', headers={'Authorization': f'Bearer {token}'}).status_code == 401


def test_case_insensitive_login_and_duplicate_signup(client):
    signup(client, 'alice+tag@example.com')
    login(client, 'ALICE+TAG@example.com')
    response = client.post('/api/v1/auth/signup', json={'email': 'ALICE+TAG@example.com', 'password': 'test-password'})
    assert response.status_code == 400
    # '+' must not become a regex operator when looking up an email.
    response = client.post('/api/v1/auth/login/access-token', data={'username': 'aliceeeeeetag@example.com', 'password': 'test-password'})
    assert response.status_code == 401


def test_wrong_password_and_inactive_user(client):
    user = signup(client)
    assert client.post('/api/v1/auth/login/access-token', data={'username': 'alice@example.com', 'password': 'wrong'}).status_code == 401
    headers = login(client)
    with MongoClient(settings.MONGODB_URL.get_secret_value()) as mongo:
        mongo[settings.MONGODB_DB_NAME].users.update_one({'_id': ObjectId(user['id'])}, {'$set': {'is_active': False}})
    assert client.get('/api/v1/auth/me', headers=headers).status_code == 403


def test_contacts_are_isolated_between_users(client):
    signup(client)
    alice = login(client)
    created = client.post('/api/v1/contacts/', headers=alice, json={'name': 'Alice contact', 'phone_number': '77 123 45 67'})
    assert created.status_code == 200, created.text
    contact = created.json()
    assert contact['phone_number'] == '+221771234567'
    signup(client, 'bob@example.com')
    bob = login(client, 'bob@example.com')
    assert client.get('/api/v1/contacts/', headers=bob).json() == []
    url = f"/api/v1/contacts/{contact['id']}"
    assert client.get(url, headers=bob).status_code == 404
    assert client.put(url, headers=bob, json={'name': 'Stolen'}).status_code == 404
    assert client.delete(url, headers=bob).status_code == 404
    assert client.get(url, headers=alice).json()['name'] == 'Alice contact'
    assert client.put(url, headers=alice, json={'name': 'Updated'}).status_code == 200
    assert client.delete(url, headers=alice).status_code == 200


def test_pagination_and_validation_errors_do_not_echo_passwords(client):
    response = client.post('/api/v1/auth/signup', json={'email': 'alice@example.com', 'password': 'tiny'})
    assert response.status_code == 400
    assert 'tiny' not in response.text
    signup(client)
    headers = login(client)
    assert client.get('/api/v1/contacts/?limit=-1', headers=headers).status_code == 400
    assert client.get('/api/v1/sms/history?skip=-1', headers=headers).status_code == 400
    assert client.get('/api/v1/contacts/not-an-id', headers=headers).status_code == 404


@pytest.mark.parametrize('changes', [
    {'name': None}, {'phone_number': None}, {'phone_number': ''}, {'name': ''},
])
def test_invalid_contact_updates_do_not_corrupt_saved_data(client, changes):
    signup(client)
    headers = login(client)
    contact = client.post('/api/v1/contacts/', headers=headers, json={'name': 'Valid', 'phone_number': '771234567'}).json()
    url = f"/api/v1/contacts/{contact['id']}"
    assert client.put(url, headers=headers, json=changes).status_code == 400
    saved = client.get(url, headers=headers).json()
    assert saved['name'] == 'Valid'
    assert saved['phone_number'] == '+221771234567'


def test_cors_preflight_only_allows_configured_origin(client):
    response = client.options('/api/v1/contacts/', headers={
        'Origin': 'http://localhost:5173', 'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'Authorization',
    })
    assert response.status_code == 200
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5173'
    response = client.options('/api/v1/contacts/', headers={
        'Origin': 'https://untrusted.example', 'Access-Control-Request-Method': 'GET',
    })
    assert 'access-control-allow-origin' not in response.headers


def test_sms_send_history_and_owner_checks(client, monkeypatch):
    signup(client)
    alice = login(client)
    sender = AsyncMock(return_value={'outboundSMSMessageRequest': {'resourceURL': 'https://api.orange.com/messages/test-id'}})
    monkeypatch.setattr(orange_sms_service, 'send_sms', sender)
    response = client.post('/api/v1/sms/send', headers=alice, json={'recipient_number': '771234567', 'message': 'Test only', 'recipient_id': ''})
    assert response.status_code == 200, response.text
    message = response.json()
    assert message['status'] == 'sent'
    sender.assert_awaited_once_with('+221771234567', 'Test only')
    assert len(client.get('/api/v1/sms/history', headers=alice).json()) == 1
    signup(client, 'bob@example.com')
    bob = login(client, 'bob@example.com')
    assert client.get('/api/v1/sms/history', headers=bob).json() == []
    assert client.get(f"/api/v1/sms/{message['id']}", headers=bob).status_code == 404
    assert client.get(f"/api/v1/sms/{message['id']}/status", headers=bob).status_code == 404
    # Operator delivery receipts are not invented from an undocumented polling URL.
    assert client.get(f"/api/v1/sms/{message['id']}/status", headers=alice).status_code == 501


def test_sms_cannot_reference_another_users_contact(client, monkeypatch):
    signup(client)
    alice = login(client)
    contact = client.post('/api/v1/contacts/', headers=alice, json={'name': 'Private', 'phone_number': '771234567'}).json()
    signup(client, 'bob@example.com')
    bob = login(client, 'bob@example.com')
    sender = AsyncMock()
    monkeypatch.setattr(orange_sms_service, 'send_sms', sender)
    response = client.post('/api/v1/sms/send', headers=bob, json={'recipient_number': '771234567', 'message': 'Test only', 'recipient_id': contact['id']})
    assert response.status_code == 404
    sender.assert_not_awaited()
    assert client.get('/api/v1/sms/history', headers=bob).json() == []


@pytest.mark.parametrize('status_code,stored_status', [(502, 'failed'), (504, 'pending')])
def test_sms_failure_and_ambiguous_timeout(client, monkeypatch, status_code, stored_status):
    signup(client)
    headers = login(client)
    sender = AsyncMock(side_effect=HTTPException(status_code=status_code, detail='Service indisponible'))
    monkeypatch.setattr(orange_sms_service, 'send_sms', sender)
    response = client.post('/api/v1/sms/send', headers=headers, json={'recipient_number': '771234567', 'message': 'Test only'})
    assert response.status_code == status_code
    history = client.get('/api/v1/sms/history', headers=headers).json()
    assert history[0]['status'] == stored_status
    sender.assert_awaited_once()


def test_unexpected_error_is_sanitized_and_has_cors(client, monkeypatch):
    signup(client)
    headers = login(client)
    headers['Origin'] = 'http://localhost:5173'
    monkeypatch.setattr(orange_sms_service, 'send_sms', AsyncMock(side_effect=RuntimeError('private-provider-detail')))
    response = client.post('/api/v1/sms/send', headers=headers, json={'recipient_number': '771234567', 'message': 'Test only'})
    assert response.status_code == 500
    assert 'private-provider-detail' not in response.text
    assert response.headers['access-control-allow-origin'] == 'http://localhost:5173'
