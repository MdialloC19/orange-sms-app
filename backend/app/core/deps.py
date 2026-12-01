from bson.errors import InvalidId
import jwt
from beanie import PydanticObjectId
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pydantic import ValidationError
from pymongo.asynchronous.database import AsyncDatabase

from app.api import schemas
from app.core import security
from app.core.config import settings
from app.db import models
from app.db.database import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f'{settings.API_V1_STR}/auth/login/access-token')


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: AsyncDatabase = Depends(get_db)
) -> models.User:
    invalid_credentials = HTTPException(
        status_code=401,
        detail='Impossible de valider les identifiants',
        headers={'WWW-Authenticate': 'Bearer'},
    )
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY.get_secret_value(),
            algorithms=[security.ALGORITHM],
            options={'require': ['exp', 'sub']},
        )
        token_data = schemas.TokenPayload(**payload)
        user_id = PydanticObjectId(token_data.sub)
    except (jwt.InvalidTokenError, ValidationError, ValueError, InvalidId, TypeError):
        raise invalid_credentials from None

    user = await models.User.get(user_id)
    if user is None:
        raise invalid_credentials
    if not user.is_active:
        raise HTTPException(status_code=403, detail='Utilisateur inactif')
    return user


async def get_current_active_superuser(
    current_user: models.User = Depends(get_current_user),
) -> models.User:
    if not current_user.is_superuser:
        raise HTTPException(status_code=403, detail="L'utilisateur n'a pas les privilèges suffisants")
    return current_user
