from types import SimpleNamespace
from unittest.mock import AsyncMock

import bcrypt
import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from app.core.config import Settings
from app.core.security import get_password_hash, verify_password
from app.db import database
from app.utils.phone_validation import validate_senegal_phone


def test_new_password_hash_and_legacy_bcrypt():
    hashed = get_password_hash('test-password')
    assert hashed.startswith('$argon2')
    assert verify_password('test-password', hashed)
    assert not verify_password('incorrect', hashed)
    old_hash = bcrypt.hashpw(b'test-password', bcrypt.gensalt()).decode()
    assert verify_password('test-password', old_hash)
    assert not verify_password('test-password', 'invalid-hash')


def test_signing_key_is_required_and_must_not_be_short():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, SECRET_KEY='too-short')


@pytest.mark.parametrize('number', ['771234567', '+221771234567', '221771234567', '77 123 45 67'])
def test_supported_phone_formats(number):
    assert validate_senegal_phone(number) == (True, '+221771234567')


@pytest.mark.parametrize('number', ['7,1234567', '77123456', '+33771234567'])
def test_invalid_phone_formats(number):
    assert not validate_senegal_phone(number)[0]


async def test_database_pool_is_initialized_once_and_closed(monkeypatch):
    db = object()
    close = AsyncMock()
    ping = AsyncMock()
    init = AsyncMock()

    class Client:
        admin = SimpleNamespace(command=ping)
        def __getitem__(self, name):
            return db
        async def close(self):
            await close()

    created = []
    def factory(*args, **kwargs):
        created.append(kwargs)
        return Client()

    monkeypatch.setattr(database, 'AsyncMongoClient', factory)
    monkeypatch.setattr(database, 'init_beanie', init)
    app = FastAPI()
    async with database.database_lifespan(app):
        request = SimpleNamespace(app=app)
        assert await database.get_db(request) is db
        assert await database.get_db(request) is db
        assert len(created) == 1
        init.assert_awaited_once()
    close.assert_awaited_once()
    assert app.state.database is None


async def test_database_startup_failure_closes_pool_without_fallback(monkeypatch):
    close = AsyncMock()
    class Client:
        admin = SimpleNamespace(command=AsyncMock(side_effect=RuntimeError('connection failed')))
        def __getitem__(self, name):
            return object()
        async def close(self):
            await close()
    monkeypatch.setattr(database, 'AsyncMongoClient', lambda *args, **kwargs: Client())
    app = FastAPI()
    with pytest.raises(RuntimeError):
        async with database.database_lifespan(app):
            pytest.fail('Startup must fail')
    close.assert_awaited_once()
    assert app.state.database is None
