from contextlib import asynccontextmanager

from beanie import init_beanie
from fastapi import FastAPI, HTTPException, Request
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import settings
from app.db.models import Contact, SMSMessage, User


@asynccontextmanager
async def database_lifespan(app: FastAPI):
    """One connection pool per application process, closed even on startup failure."""
    client = AsyncMongoClient(
        settings.MONGODB_URL.get_secret_value(),
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=5000,
    )
    try:
        database = client[settings.MONGODB_DB_NAME]
        await client.admin.command('ping')
        await init_beanie(database=database, document_models=[User, Contact, SMSMessage])
        app.state.database = database
        yield
    finally:
        app.state.database = None
        await client.close()


async def get_db(request: Request) -> AsyncDatabase:
    database = getattr(request.app.state, 'database', None)
    if database is None:
        raise HTTPException(status_code=503, detail='Base de données indisponible')
    return database
