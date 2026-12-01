import math
import time
from typing import Dict
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import settings


class OrangeSMSService:
    """Orange requests have bounded timeouts and never log credentials or payloads."""

    def __init__(self):
        self.access_token: str | None = None
        self.token_expires_at = 0.0

    async def get_access_token(self) -> str:
        secret = settings.ORANGE_CLIENT_SECRET.get_secret_value()
        if not settings.ORANGE_CLIENT_ID or not secret:
            raise HTTPException(status_code=503, detail='Service SMS non configuré')
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    settings.ORANGE_AUTH_URL,
                    auth=(settings.ORANGE_CLIENT_ID, secret),
                    data={'grant_type': 'client_credentials'},
                    headers={'Accept': 'application/json'},
                )
                response.raise_for_status()
                result = response.json()
                token = result['access_token']
                expires_in = float(result['expires_in'])
                if not isinstance(token, str) or not token or not math.isfinite(expires_in) or expires_in <= 0:
                    raise ValueError('Invalid token response')
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            raise HTTPException(status_code=502, detail='Authentification du service SMS impossible') from None
        self.access_token = token
        self.token_expires_at = time.monotonic() + max(0, expires_in - 30)
        return token

    async def send_sms(self, phone_number: str, message: str) -> Dict:
        if not settings.ORANGE_SENDER_ADDRESS:
            raise HTTPException(status_code=503, detail='Adresse expéditeur SMS non configurée')
        if not self.access_token or time.monotonic() >= self.token_expires_at:
            await self.get_access_token()

        sender = f'tel:{settings.ORANGE_SENDER_ADDRESS}'
        endpoint = f'{settings.ORANGE_SMS_URL.rstrip("/")}/{quote(sender, safe="")}/requests'
        payload = {
            'outboundSMSMessageRequest': {
                'address': f'tel:{phone_number}',
                'senderAddress': sender,
                'outboundSMSTextMessage': {'message': message},
            }
        }
        if settings.ORANGE_SENDER_NAME:
            payload['outboundSMSMessageRequest']['senderName'] = settings.ORANGE_SENDER_NAME
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    endpoint,
                    headers={'Authorization': f'Bearer {self.access_token}', 'Accept': 'application/json'},
                    json=payload,
                )
                if response.status_code == 401:
                    self.access_token = None
                    self.token_expires_at = 0.0
                response.raise_for_status()
                result = response.json()
                if not isinstance(result, dict):
                    raise ValueError('Invalid SMS response')
                receipt = result.get('outboundSMSMessageRequest')
                if not isinstance(receipt, dict) or not isinstance(receipt.get('resourceURL'), str) or not receipt['resourceURL'].strip():
                    raise ValueError('Missing SMS receipt')
                return result
        except httpx.TimeoutException:
            # Never retry automatically: a timed-out send may already have been billed.
            raise HTTPException(status_code=504, detail="Délai du service SMS dépassé ; vérifier l'historique avant de réessayer") from None
        except (httpx.HTTPError, ValueError):
            raise HTTPException(status_code=502, detail="Échec de l'envoi auprès du service SMS") from None

    async def get_sms_delivery_status(self, message_id: str) -> Dict:
        # Orange documents delivery-receipt subscriptions, not this prototype's polling URL.
        raise HTTPException(status_code=501, detail='Suivi de livraison opérateur non implémenté')


orange_sms_service = OrangeSMSService()
