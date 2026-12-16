"""API da Produção de Conteúdo — bots de vídeo, jobs e download."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import FileResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.audit import record_audit
from api.deps import get_current_user, get_db, limit_authenticated_write, require_role
from api.errors import APIError
from api.ratelimit import client_ip
from api.schemas.common import PaginatedResponse, PaginationParams, paginate
from api.schemas.content import (
    ContentBotCreate,
    ContentBotResponse,
    ContentBotUpdate,
    ContentCredentialWrite,
    ContentJobResponse,
)
from core.content_bot_settings import ContentBotSettings
from core.content_media import load_image_bytes, verify_media_token
from core.crypto import encrypt, fingerprint
from core.models import Bot, ContentBot, ContentVideoJob, User

router = APIRouter(prefix="/content", tags=["content"])
AdminUser = Annotated[User, Depends(require_role("admin"))]
ViewerUser = Annotated[User, Depends(get_current_user)]
_JOB_NOT_FOUND = "Job não encontrado"


def _owned_bot(session: Session, bot_id: UUID, owner_id: UUID) -> ContentBot:
    bot = session.scalar(
        select(ContentBot).where(ContentBot.id == bot_id, ContentBot.owner_id == owner_id)
    )
    if bot is None:
        raise APIError(404, "NOT_FOUND", "Bot de conteúdo não encontrado")
    return bot


def _owned_source(session: Session, source_bot_id: UUID, owner_id: UUID) -> Bot:
    bot = session.scalar(
        select(Bot).where(Bot.id == source_bot_id, Bot.owner_id == owner_id)
    )
    if bot is None:
        raise APIError(422, "VALIDATION_ERROR", "Bot do Espelho inválido nesta conta")
    return bot


def _owned_job(session: Session, job_id: UUID, owner_id: UUID) -> ContentVideoJob:
    job = session.scalar(
        select(ContentVideoJob).where(
            ContentVideoJob.id == job_id, ContentVideoJob.owner_id == owner_id
        )
    )
    if job is None:
        raise APIError(404, "NOT_FOUND", _JOB_NOT_FOUND)
    return job


def _settings(bot: ContentBot) -> ContentBotSettings:
    try:
        return ContentBotSettings.model_validate(bot.settings or {})
    except Exception:
        return ContentBotSettings()


def _bot_response(bot: ContentBot) -> ContentBotResponse:
    return ContentBotResponse(
        id=bot.id,
        name=bot.name,
        slug=bot.slug,
        status=bot.status,
        source_bot_id=bot.source_bot_id,
        settings=_settings(bot),
        has_api_key=bool(bot.api_key_ciphertext),
        api_key_fingerprint=bot.api_key_fingerprint,
        created_at=bot.created_at,
        updated_at=bot.updated_at,
    )


def _job_response(job: ContentVideoJob) -> ContentJobResponse:
    return ContentJobResponse(
        id=job.id,
        content_bot_id=job.content_bot_id,
        source_bot_id=job.source_bot_id,
        product_key=job.product_key,
        product_type=job.product_type,
        title=job.title,
        aspect_ratio=job.aspect_ratio,
        provider=job.provider,
        model=job.model,
        status=job.status,
        error_message=job.error_message,
        has_video=bool(job.video_path),
        created_at=job.created_at,
        updated_at=job.updated_at,
        completed_at=job.completed_at,
    )


@router.get("/bots")
def list_content_bots(
    user: ViewerUser,
    session: Annotated[Session, Depends(get_db)],
) -> list[ContentBotResponse]:
    rows = session.scalars(
        select(ContentBot)
        .where(ContentBot.owner_id == user.tenant_id)
        .order_by(ContentBot.created_at.desc())
    ).all()
    return [_bot_response(r) for r in rows]


@router.post(
    "/bots",
    status_code=201,
    dependencies=[Depends(limit_authenticated_write)],
)
def create_content_bot(
    payload: ContentBotCreate,
    request: Request,
    admin: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> ContentBotResponse:
    _owned_source(session, payload.source_bot_id, admin.tenant_id)
    if session.scalar(
        select(ContentBot.id).where(
            ContentBot.owner_id == admin.tenant_id, ContentBot.slug == payload.slug
        )
    ):
        raise APIError(409, "CONFLICT", "Já existe um bot de conteúdo com este slug")
    settings = payload.settings or ContentBotSettings()
    bot = ContentBot(
        owner_id=admin.tenant_id,
        name=payload.name.strip(),
        slug=payload.slug,
        status="paused",
        source_bot_id=payload.source_bot_id,
        settings=settings.model_dump(mode="json"),
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    session.add(bot)
    session.flush()
    response = _bot_response(bot)
    record_audit(
        session,
        admin,
        "content_bot",
        str(bot.id),
        "create",
        None,
        response.model_dump(mode="json"),
        client_ip(request),
    )
    session.commit()
    return response


@router.get("/bots/{bot_id}")
def get_content_bot(
    bot_id: UUID,
    user: ViewerUser,
    session: Annotated[Session, Depends(get_db)],
) -> ContentBotResponse:
    return _bot_response(_owned_bot(session, bot_id, user.tenant_id))


@router.patch(
    "/bots/{bot_id}",
    dependencies=[Depends(limit_authenticated_write)],
)
def update_content_bot(
    bot_id: UUID,
    payload: ContentBotUpdate,
    request: Request,
    admin: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> ContentBotResponse:
    bot = _owned_bot(session, bot_id, admin.tenant_id)
    before = _bot_response(bot).model_dump(mode="json")
    changes = payload.model_dump(exclude_unset=True)
    if "source_bot_id" in changes and changes["source_bot_id"] is not None:
        _owned_source(session, changes["source_bot_id"], admin.tenant_id)
    if "slug" in changes and changes["slug"] and session.scalar(
        select(ContentBot.id).where(
            ContentBot.owner_id == admin.tenant_id,
            ContentBot.slug == changes["slug"],
            ContentBot.id != bot.id,
        )
    ):
        raise APIError(409, "CONFLICT", "Já existe um bot de conteúdo com este slug")
    if "settings" in changes and payload.settings is not None:
        changes["settings"] = payload.settings.model_dump(mode="json")
    if "name" in changes and changes["name"]:
        changes["name"] = changes["name"].strip()
    for field, value in changes.items():
        setattr(bot, field, value)
    if (
        changes.get("status") == "active"
        and bot.settings.get("provider") != "stub"
        and not bot.api_key_ciphertext
    ):
        raise APIError(422, "VALIDATION_ERROR", "Informe a chave de API antes de ativar")
    bot.updated_at = datetime.now(timezone.utc)
    session.flush()
    response = _bot_response(bot)
    record_audit(
        session,
        admin,
        "content_bot",
        str(bot.id),
        "update",
        before,
        response.model_dump(mode="json"),
        client_ip(request),
    )
    session.commit()
    return response


@router.put(
    "/bots/{bot_id}/credentials",
    status_code=204,
    dependencies=[Depends(limit_authenticated_write)],
)
def put_content_credentials(
    bot_id: UUID,
    payload: ContentCredentialWrite,
    request: Request,
    admin: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> Response:
    bot = _owned_bot(session, bot_id, admin.tenant_id)
    before_fp = bot.api_key_fingerprint
    value = payload.value.strip()
    bot.api_key_ciphertext = encrypt(value)
    bot.api_key_fingerprint = fingerprint(value)
    bot.updated_at = datetime.now(timezone.utc)
    record_audit(
        session,
        admin,
        "content_bot",
        str(bot.id),
        "credentials",
        {"fingerprint": before_fp},
        {"fingerprint": bot.api_key_fingerprint},
        client_ip(request),
    )
    session.commit()
    return Response(status_code=204)


@router.get("/jobs")
def list_jobs(
    user: ViewerUser,
    session: Annotated[Session, Depends(get_db)],
    content_bot_id: Annotated[UUID | None, Query()] = None,
    status: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 50,
    sort: Annotated[str, Query()] = "-created_at",
) -> PaginatedResponse[ContentJobResponse]:
    stmt = select(ContentVideoJob).where(ContentVideoJob.owner_id == user.tenant_id)
    if content_bot_id:
        stmt = stmt.where(ContentVideoJob.content_bot_id == content_bot_id)
    if status:
        stmt = stmt.where(ContentVideoJob.status == status)
    pagination = PaginationParams(page=page, page_size=page_size, sort=sort)
    rows, total = paginate(
        session,
        stmt,
        pagination,
        {"created_at": ContentVideoJob.created_at, "status": ContentVideoJob.status},
    )
    return PaginatedResponse(
        items=[_job_response(r) for r in rows],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post(
    "/jobs/{job_id}/approve",
    dependencies=[Depends(limit_authenticated_write)],
)
def approve_job(
    job_id: UUID,
    request: Request,
    admin: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> ContentJobResponse:
    job = _owned_job(session, job_id, admin.tenant_id)
    if job.status != "pending":
        raise APIError(409, "CONFLICT", "Só jobs pendentes podem ser aprovados")
    if not job.video_path:
        raise APIError(409, "CONFLICT", "Job sem arquivo de vídeo")
    before = job.status
    job.status = "approved"
    job.updated_at = datetime.now(timezone.utc)
    record_audit(
        session,
        admin,
        "content_job",
        str(job.id),
        "approve",
        {"status": before},
        {"status": "approved"},
        client_ip(request),
    )
    session.commit()
    return _job_response(job)


@router.post(
    "/jobs/{job_id}/reject",
    dependencies=[Depends(limit_authenticated_write)],
)
def reject_job(
    job_id: UUID,
    request: Request,
    admin: AdminUser,
    session: Annotated[Session, Depends(get_db)],
) -> ContentJobResponse:
    job = _owned_job(session, job_id, admin.tenant_id)
    if job.status != "pending":
        raise APIError(409, "CONFLICT", "Só jobs pendentes podem ser reprovados")
    before = job.status
    job.status = "rejected"
    job.updated_at = datetime.now(timezone.utc)
    record_audit(
        session,
        admin,
        "content_job",
        str(job.id),
        "reject",
        {"status": before},
        {"status": "rejected"},
        client_ip(request),
    )
    session.commit()
    return _job_response(job)


@router.get("/jobs/{job_id}/download")
def download_job(
    job_id: UUID,
    user: ViewerUser,
    session: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    job = _owned_job(session, job_id, user.tenant_id)
    if job.status != "approved":
        raise APIError(409, "CONFLICT", "Download só para vídeos aprovados")
    path = Path(job.video_path or "")
    if not path.is_file():
        raise APIError(404, "NOT_FOUND", "Arquivo de vídeo ausente")
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"{job.title[:40] or job.id}.mp4".replace("/", "-"),
    )


@router.get("/media/{token}")
def public_media(token: str) -> Response:
    """URL temporária da foto do produto (Agnes keyframe). Sem auth de usuário."""
    job_id = verify_media_token(token)
    if job_id is None:
        raise APIError(404, "NOT_FOUND", "Mídia expirada ou inválida")
    data = load_image_bytes(job_id)
    if not data:
        raise APIError(404, "NOT_FOUND", "Mídia não encontrada")
    return Response(content=data, media_type="image/jpeg")
