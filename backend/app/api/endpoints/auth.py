import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from app.api import schemas
from app.core import security
from app.core.deps import get_current_user
from app.db import models
from app.db.database import get_db

router = APIRouter()


def email_query(email: str) -> dict:
    # Escape regex metacharacters, including '+' and '.', in legacy case-insensitive lookups.
    return {'email': {'$regex': f'^{re.escape(email.strip())}$', '$options': 'i'}}


@router.post('/login/access-token', response_model=schemas.Token)
async def login_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(), db=Depends(get_db)
) -> Any:
    user = await models.User.find_one(email_query(form_data.username))
    if user is None or not security.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=401,
            detail='Email ou mot de passe incorrect',
            headers={'WWW-Authenticate': 'Bearer'},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail='Utilisateur inactif')
    return {'access_token': security.create_access_token(str(user.id)), 'token_type': 'bearer'}


@router.post('/signup', response_model=schemas.User)
async def create_user(user_in: schemas.UserCreate, db=Depends(get_db)) -> Any:
    if await models.User.find_one(email_query(str(user_in.email))):
        raise HTTPException(status_code=400, detail='Cet email est déjà utilisé')
    user = models.User(
        email=str(user_in.email).lower(),
        hashed_password=security.get_password_hash(user_in.password),
        full_name=user_in.full_name,
        is_active=True,
        is_superuser=False,
    )
    try:
        await user.save()
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail='Cet email est déjà utilisé') from None
    return user


@router.get('/me', response_model=schemas.User)
async def read_current_user(current_user: models.User = Depends(get_current_user)):
    return current_user
