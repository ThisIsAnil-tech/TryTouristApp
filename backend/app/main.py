import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from app.core.config import settings
from app.core.database import connect_to_databases, close_databases
from app.core.logging import configure_logging
from app.workers import risk_refresher
from app.api.routers import auth, users, devices, locations, risk, sos, communications, mesh, experiments, admin, settings as settings_router, health, webhooks, identity

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Permissions-Policy'] = 'geolocation=(self), microphone=(self), camera=()'
        if settings.app_env != 'development':
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
        response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'self'"
        return response

@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    await connect_to_databases(settings.mongodb_uri, settings.mongodb_db_name, settings.redis_connection_url)
    refresher = asyncio.create_task(risk_refresher.run_forever()) if settings.risk_refresh_enabled else None
    yield
    if refresher:
        refresher.cancel()
    await close_databases()

app = FastAPI(title=settings.app_name, version='1.0.0', description='Intelligent tourist safety backend.', lifespan=lifespan)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True, allow_methods=['GET','POST','PUT','PATCH','DELETE','OPTIONS'], allow_headers=['Authorization','Content-Type','X-Mesh-Gateway-Secret'])

for router in [health.router, auth.router, users.router, devices.router, locations.router, risk.router, sos.router, communications.router, mesh.router, experiments.router, admin.router, settings_router.router, webhooks.router, identity.router, identity.ledger_router]:
    app.include_router(router, prefix=settings.api_prefix)

@app.get('/')
async def root():
    return {'name': settings.app_name, 'docs': '/docs'}
