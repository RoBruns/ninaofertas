"""Aplicacao FastAPI da camada de gestao."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.errors import install_error_handlers
from api.ratelimit import limiter
from api.schemas.common import ErrorEnvelope
from api.routers import (
    accounts,
    alerts,
    audit,
    auth,
    bots,
    campaigns,
    content,
    credentials,
    expenses,
    events,
    groups,
    health,
    link_preview,
    metrics,
    niches,
    phones,
    platforms,
    platform,
    sales,
    system,
    tasks,
    users,
    v3_ops,
    webhooks,
)
from api.security import validate_security_config


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    validate_security_config()
    limiter.clear()
    yield


# Toda resposta de erro usa o envelope {"error": {code, message, fields}}
# (api/errors.py). Declarar aqui publica esse formato no OpenAPI, de onde o
# dashboard gera os tipos — sem isso o contrato mostrava só o 422 padrão do
# FastAPI, que a API nunca devolve.
_ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    status: {"model": ErrorEnvelope, "description": description}
    for status, description in (
        (401, "Não autenticado"),
        (403, "Sem permissão"),
        (404, "Não encontrado"),
        (409, "Conflito (ex.: entidade em uso)"),
        (422, "Dados inválidos"),
        (429, "Limite de requisições"),
        (500, "Erro interno"),
    )
}

app = FastAPI(
    title="Nina Bot API",
    version="0.5.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
    lifespan=lifespan,
    responses=_ERROR_RESPONSES,
)

origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

install_error_handlers(app)
app.include_router(health.router, prefix="/api")
app.include_router(link_preview.router, prefix="/api")
app.include_router(auth.router, prefix="/api")
app.include_router(users.router, prefix="/api")
app.include_router(audit.router, prefix="/api")
app.include_router(platforms.router, prefix="/api")
app.include_router(accounts.router, prefix="/api")
app.include_router(alerts.router, prefix="/api")
app.include_router(events.router, prefix="/api")
app.include_router(credentials.router, prefix="/api")
app.include_router(niches.router, prefix="/api")
app.include_router(phones.router, prefix="/api")
app.include_router(groups.router, prefix="/api")
app.include_router(bots.router, prefix="/api")
app.include_router(content.router, prefix="/api")
app.include_router(expenses.router, prefix="/api")
app.include_router(campaigns.router, prefix="/api")
app.include_router(sales.router, prefix="/api")
app.include_router(metrics.router, prefix="/api")
app.include_router(system.router, prefix="/api")
app.include_router(tasks.router, prefix="/api")

app.include_router(platform.router, prefix="/api")
app.include_router(v3_ops.router, prefix="/api")
app.include_router(webhooks.router, prefix="/api")
