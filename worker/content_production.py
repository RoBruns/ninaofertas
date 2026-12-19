"""Ciclo de Produção de Conteúdo — seleção + geração assíncrona (fora do espelho)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from core import db, relogio
from core.content_bot_settings import ContentBotSettings, FREE_MODELS
from core.content_media import (
    ProductImage,
    load_image_bytes,
    public_media_url,
    resolver_imagem_produto,
    save_image_bytes,
    sign_media_token,
)
from core.content_product_type import tipo_produto
from core.content_selection import CandidateItem, JobHistory, selecionar_itens
from core.content_storage import aplicar_watermark_e_proporcao, download_video, path_for_job
from core.crypto import decrypt
from core.link_parser import detectar_loja, extrair_links_oferta
from core.models import ContentBot, ContentVideoJob, MirrorInbox
from core.product_key import chave_produto
from core.video_providers.base import ProviderError, VideoSubmitRequest
from core.video_providers.registry import get_provider
from worker.filters import titulo_mensagem_espelho

logger = logging.getLogger(__name__)


def _api_key(bot: ContentBot) -> str:
    if not bot.api_key_ciphertext:
        return ""
    try:
        return decrypt(bot.api_key_ciphertext)
    except Exception:
        return ""


def _settings(bot: ContentBot) -> ContentBotSettings:
    try:
        return ContentBotSettings.model_validate(bot.settings or {})
    except Exception:
        return ContentBotSettings()


def _enrich_candidate(item: MirrorInbox) -> CandidateItem | None:
    titulo = titulo_mensagem_espelho(item.body_text or "") or (item.body_text or "")[:120]
    links = extrair_links_oferta(item.body_text or "")
    url = links[0].url if links else ""
    loja = detectar_loja(url) if url else None
    key = chave_produto(url, loja=loja, titulo=titulo) if url or titulo else None
    if not key:
        key = f"inbox:{item.id}"
    img = resolver_imagem_produto(
        body_text=item.body_text or "",
        media_path=item.media_path,
        has_media=bool(item.has_media),
    )
    return CandidateItem(
        inbox_id=item.id,
        product_key=key,
        product_type=tipo_produto(titulo),
        title=titulo[:200],
        created_at=item.created_at or relogio.agora_br(),
        has_image=img.ok,
    )


def _historico(session: Session, content_bot_id: UUID) -> list[JobHistory]:
    rows = session.scalars(
        select(ContentVideoJob).where(ContentVideoJob.content_bot_id == content_bot_id)
    ).all()
    return [
        JobHistory(
            product_key=r.product_key,
            product_type=r.product_type or "",
            created_at=r.created_at or relogio.agora_br(),
            status=r.status,
        )
        for r in rows
    ]


def _imagem_do_inbox(src: MirrorInbox | None) -> ProductImage:
    return resolver_imagem_produto(
        body_text=(src.body_text if src else "") or "",
        media_path=src.media_path if src else None,
        has_media=bool(src.has_media) if src else False,
    )


def _criar_job(
    session: Session,
    bot: ContentBot,
    settings: ContentBotSettings,
    item: CandidateItem,
    src: MirrorInbox | None,
    *,
    provider: str,
    model: str,
) -> bool:
    idem = f"{bot.id}:{item.product_key}"
    if session.scalar(
        select(ContentVideoJob.id).where(ContentVideoJob.idempotency_key == idem)
    ):
        return False
    img = _imagem_do_inbox(src)
    if not img.ok:
        return False
    job_id = uuid4()
    token = sign_media_token(job_id)
    if img.raw:
        save_image_bytes(job_id, img.raw)
    image_url = img.url or public_media_url(token)
    prompt = f"{settings.base_prompt}\n\nProduct: {item.title}".strip()
    session.add(
        ContentVideoJob(
            id=job_id,
            owner_id=bot.owner_id,
            content_bot_id=bot.id,
            source_bot_id=bot.source_bot_id,
            mirror_inbox_id=item.inbox_id,
            product_key=item.product_key,
            product_type=item.product_type,
            title=item.title,
            source_image_url=image_url,
            prompt_final=prompt[:4000],
            aspect_ratio=settings.aspect_ratio,
            provider=provider,
            model=model,
            media_token=token,
            idempotency_key=idem,
            status="queued",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
    )
    return True


def _enfileirar(session: Session, bot: ContentBot, settings: ContentBotSettings) -> int:
    inbox = list(
        session.scalars(
            select(MirrorInbox).where(
                MirrorInbox.bot_id == bot.source_bot_id,
                MirrorInbox.status.in_(("pending", "done")),
            )
        ).all()
    )
    by_id = {i.id: i for i in inbox}
    candidatos = [c for row in inbox if (c := _enrich_candidate(row))]
    hoje = relogio.agora_br().date()
    escolhidos = selecionar_itens(candidatos, _historico(session, bot.id), hoje=hoje)
    provider = settings.provider
    model = FREE_MODELS[provider]
    criados = sum(
        1
        for item in escolhidos
        if _criar_job(
            session,
            bot,
            settings,
            item,
            by_id.get(item.inbox_id),
            provider=provider,
            model=model,
        )
    )
    if criados:
        session.flush()
    return criados


def _mark_error(job: ContentVideoJob, message: str) -> None:
    job.status = "error"
    job.error_message = message[:500]
    job.updated_at = datetime.now(timezone.utc)


def _resolve_agnes_url(job: ContentVideoJob) -> str | None:
    image_url = job.source_image_url
    if image_url and image_url.startswith("http"):
        return image_url
    if job.media_token:
        image_url = public_media_url(job.media_token)
    if image_url and image_url.startswith("http"):
        return image_url
    return None


def _submit_one(bot: ContentBot, job: ContentVideoJob) -> None:
    settings = _settings(bot)
    key = _api_key(bot) if settings.provider != "stub" else ""
    provider = get_provider(job.provider, job.model)
    raw = load_image_bytes(job.id)
    image = ProductImage(url=job.source_image_url, raw=raw)
    if not image.ok and not job.source_image_url:
        _mark_error(job, "sem_foto_produto")
        return
    image_url = job.source_image_url
    if settings.provider == "agnes":
        image_url = _resolve_agnes_url(job)
        if not image_url:
            _mark_error(job, "sem_url_publica_para_agnes")
            return
    try:
        result = provider.submit(
            VideoSubmitRequest(
                prompt=job.prompt_final,
                aspect_ratio=job.aspect_ratio,
                seconds=settings.seconds,
                image_url=image_url,
                image_bytes=raw,
            ),
            api_key=key,
        )
    except ProviderError as exc:
        _mark_error(job, "promo_ou_cobranca" if exc.billing else str(exc))
        return
    job.external_job_id = result.external_job_id
    job.status = "generating"
    job.updated_at = datetime.now(timezone.utc)


def _poll_one(bot: ContentBot, job: ContentVideoJob) -> None:
    if not job.external_job_id:
        _mark_error(job, "sem_external_job_id")
        return
    settings = _settings(bot)
    key = _api_key(bot) if settings.provider != "stub" else ""
    provider = get_provider(job.provider, job.model)
    try:
        polled = provider.poll(job.external_job_id, api_key=key)
    except ProviderError as exc:
        _mark_error(job, "promo_ou_cobranca" if exc.billing else str(exc))
        return
    if polled.status == "generating":
        return
    if polled.status == "failed":
        _mark_error(job, polled.error_message or "geracao_falhou")
        return
    if polled.status != "completed" or not polled.video_url:
        return
    dest = path_for_job(job.id)
    tmp = dest.with_suffix(".tmp.mp4")
    try:
        download_video(polled.video_url, tmp)
        aplicar_watermark_e_proporcao(
            tmp,
            dest,
            watermark=settings.watermark_text,
            aspect_ratio=job.aspect_ratio,
        )
        if tmp.exists() and tmp != dest:
            tmp.unlink(missing_ok=True)
    except Exception as exc:
        _mark_error(job, f"download_falhou: {exc}")
        return
    job.video_path = str(dest)
    job.status = "pending"
    job.completed_at = datetime.now(timezone.utc)
    job.updated_at = datetime.now(timezone.utc)


def _jobs_generating(session: Session, bot_id: UUID) -> list[ContentVideoJob]:
    return list(
        session.scalars(
            select(ContentVideoJob).where(
                ContentVideoJob.content_bot_id == bot_id,
                ContentVideoJob.status == "generating",
            )
        ).all()
    )


def _tem_generating(session: Session, bot_id: UUID) -> bool:
    return (
        session.scalar(
            select(ContentVideoJob.id).where(
                ContentVideoJob.content_bot_id == bot_id,
                ContentVideoJob.status == "generating",
            )
        )
        is not None
    )


def _proximo_queued(session: Session, bot_id: UUID) -> ContentVideoJob | None:
    return session.scalar(
        select(ContentVideoJob)
        .where(
            ContentVideoJob.content_bot_id == bot_id,
            ContentVideoJob.status == "queued",
        )
        .order_by(ContentVideoJob.created_at.asc())
        .limit(1)
    )


def _retry_rede(session: Session, bot_id: UUID) -> ContentVideoJob | None:
    erro = session.scalar(
        select(ContentVideoJob)
        .where(
            ContentVideoJob.content_bot_id == bot_id,
            ContentVideoJob.status == "error",
            ContentVideoJob.external_job_id.is_(None),
        )
        .order_by(ContentVideoJob.created_at.asc())
        .limit(1)
    )
    if erro and (erro.error_message or "").startswith("rede"):
        return erro
    return None


def processar_bots(session: Session) -> dict[str, int]:
    bots = list(
        session.scalars(select(ContentBot).where(ContentBot.status == "active")).all()
    )
    stats = {"enfileirados": 0, "submits": 0, "polls": 0}
    for bot in bots:
        settings = _settings(bot)
        stats["enfileirados"] += _enfileirar(session, bot, settings)

        for job in _jobs_generating(session, bot.id):
            _poll_one(bot, job)
            stats["polls"] += 1

        if _tem_generating(session, bot.id):
            continue

        queued = _proximo_queued(session, bot.id)
        if queued:
            _submit_one(bot, queued)
            stats["submits"] += 1
            continue

        erro = _retry_rede(session, bot.id)
        if erro:
            erro.status = "queued"
            erro.error_message = None
            _submit_one(bot, erro)
            stats["submits"] += 1
    return stats


def ciclo() -> None:
    with db.get_session() as session:
        stats = processar_bots(session)
        if any(stats.values()):
            logger.info(
                "content.ciclo enfileirados=%s submits=%s polls=%s",
                stats["enfileirados"],
                stats["submits"],
                stats["polls"],
            )
