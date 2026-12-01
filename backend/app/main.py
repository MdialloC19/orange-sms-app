from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import api_router
from app.core.config import settings
from app.db.database import database_lifespan

api = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="API pour l'envoi de SMS via Orange SMS Pro Senegal",
    openapi_url=f'{settings.API_V1_STR}/openapi.json',
    lifespan=database_lifespan,
)


@api.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Keep the existing 400 contract without echoing passwords or request bodies.
    return JSONResponse(status_code=400, content={'detail': 'Données de requête invalides'})


@api.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={'detail': 'Erreur interne du serveur'})


api.include_router(api_router, prefix=settings.API_V1_STR)


@api.get('/')
def root():
    return {'message': 'API Orange SMS Pro Senegal. Accédez à /docs pour la documentation.'}


# An outer CORS middleware also applies to error responses; no manually forged headers.
app = CORSMiddleware(
    api,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
    allow_headers=['Authorization', 'Content-Type'],
)
