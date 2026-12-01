import httpx
import pytest
from fastapi import HTTPException
from pydantic import SecretStr

from app.core.config import settings
from app.services.orange_api import OrangeSMSService
import app.services.orange_api as service_module


def use_mock_transport(monkeypatch, handler):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(service_module.httpx, 'AsyncClient', lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    monkeypatch.setattr(settings, 'ORANGE_CLIENT_ID', 'test-client-id')
    monkeypatch.setattr(settings, 'ORANGE_CLIENT_SECRET', SecretStr('test-client-secret'))
    monkeypatch.setattr(settings, 'ORANGE_SENDER_ADDRESS', '+221000000000')


async def test_correct_sender_url_token_reuse_and_expiry(monkeypatch):
    requests = []
    def handler(request):
        requests.append(request)
        if request.url.path.endswith('/token'):
            return httpx.Response(200, json={'access_token': 'test-token', 'expires_in': 3600})
        assert request.url.raw_path == b'/smsmessaging/v1/outbound/tel%3A%2B221000000000/requests'
        assert request.headers['Authorization'] == 'Bearer test-token'
        return httpx.Response(201, json={'outboundSMSMessageRequest': {'resourceURL': 'https://api.orange.com/messages/test-id'}})
    use_mock_transport(monkeypatch, handler)
    service = OrangeSMSService()
    await service.send_sms('+221771234567', 'Test only')
    await service.send_sms('+221771234567', 'Test only')
    assert len(requests) == 3  # One token, two sends.
    service.token_expires_at = 0
    await service.send_sms('+221771234567', 'Test only')
    assert len(requests) == 5


async def test_provider_errors_do_not_expose_body_or_credentials(monkeypatch):
    def handler(request):
        return httpx.Response(401, text='private-provider-detail test-client-secret')
    use_mock_transport(monkeypatch, handler)
    with pytest.raises(HTTPException) as error:
        await OrangeSMSService().send_sms('+221771234567', 'Test only')
    assert error.value.status_code == 502
    assert 'private-provider-detail' not in error.value.detail
    assert 'test-client-secret' not in error.value.detail


async def test_timeout_does_not_retry_a_send(monkeypatch):
    sends = []
    def handler(request):
        if request.url.path.endswith('/token'):
            return httpx.Response(200, json={'access_token': 'test-token', 'expires_in': 3600})
        sends.append(request)
        raise httpx.ReadTimeout('private connection detail')
    use_mock_transport(monkeypatch, handler)
    with pytest.raises(HTTPException) as error:
        await OrangeSMSService().send_sms('+221771234567', 'Test only')
    assert error.value.status_code == 504
    assert len(sends) == 1
    assert 'private connection detail' not in error.value.detail


async def test_missing_configuration_makes_no_request(monkeypatch):
    calls = []
    use_mock_transport(monkeypatch, lambda request: calls.append(request))
    monkeypatch.setattr(settings, 'ORANGE_SENDER_ADDRESS', '')
    with pytest.raises(HTTPException) as error:
        await OrangeSMSService().send_sms('+221771234567', 'Test only')
    assert error.value.status_code == 503
    assert not calls


@pytest.mark.parametrize('body', [{}, {'outboundSMSMessageRequest': None}, {'outboundSMSMessageRequest': {'resourceURL': ''}}])
async def test_malformed_provider_receipt_is_not_reported_as_success(monkeypatch, body):
    def handler(request):
        if request.url.path.endswith('/token'):
            return httpx.Response(200, json={'access_token': 'test-token', 'expires_in': 3600})
        return httpx.Response(201, json=body)
    use_mock_transport(monkeypatch, handler)
    with pytest.raises(HTTPException) as error:
        await OrangeSMSService().send_sms('+221771234567', 'Test only')
    assert error.value.status_code == 502
