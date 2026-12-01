import os
import secrets
import uuid

import pytest
from fastapi.testclient import TestClient
from pymongo import MongoClient

# Never inherit the developer's production database or JWT key.
os.environ['SECRET_KEY'] = secrets.token_urlsafe(32)
os.environ['MONGODB_URL'] = os.environ.get('TEST_MONGODB_URL', 'mongodb://127.0.0.1:27017')
os.environ['MONGODB_DB_NAME'] = f'codex_orange_test_{uuid.uuid4().hex}'
os.environ['ORANGE_CLIENT_ID'] = ''
os.environ['ORANGE_CLIENT_SECRET'] = ''
os.environ['ORANGE_SENDER_ADDRESS'] = ''

from app.core.config import settings
from app.main import app


@pytest.fixture
def client():
    if not os.environ.get('TEST_MONGODB_URL'):
        pytest.fail('Set TEST_MONGODB_URL to a disposable local MongoDB instance; see README.')
    try:
        with TestClient(app, raise_server_exceptions=False) as session:
            yield session
    finally:
        with MongoClient(settings.MONGODB_URL.get_secret_value(), serverSelectionTimeoutMS=5000) as mongo:
            mongo.drop_database(settings.MONGODB_DB_NAME)


def signup(client, email='alice@example.com'):
    response = client.post('/api/v1/auth/signup', json={
        'email': email, 'password': 'test-password', 'full_name': 'Test User',
    })
    assert response.status_code == 200, response.text
    assert 'hashed_password' not in response.json()
    return response.json()


def login(client, email='alice@example.com'):
    response = client.post('/api/v1/auth/login/access-token', data={
        'username': email, 'password': 'test-password',
    })
    assert response.status_code == 200, response.text
    return {'Authorization': f"Bearer {response.json()['access_token']}"}
