"""Configura o webhook MESSAGES_UPSERT nos telefones de escuta (ADR-049)."""

from __future__ import annotations

import os

from loguru import logger
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.evolution import EvolutionClient, EvolutionUnavailable
from core.models import Phone

ROLE_LISTEN = "listen"
ROLE_SEND = "send"
ROLE_BOTH = "both"
PHONE_ROLES = (ROLE_LISTEN, ROLE_SEND, ROLE_BOTH)
LISTEN_ROLES = frozenset({ROLE_LISTEN, ROLE_BOTH})
SEND_ROLES = frozenset({ROLE_SEND, ROLE_BOTH})


def public_api_base_url() -> str:
    return (os.getenv("PUBLIC_API_BASE_URL") or "").rstrip("/")


def webhook_secret() -> str:
    return (os.getenv("EVOLUTION_WEBHOOK_SECRET") or "").strip()


def webhook_url() -> str | None:
    base = public_api_base_url()
    secret = webhook_secret()
    if not base or not secret:
        return None
    return f"{base}/webhooks/evolution?token={secret}"


def escuta(phone: Phone | None) -> bool:
    return phone is not None and (phone.role or ROLE_SEND) in LISTEN_ROLES


def envia(phone: Phone | None) -> bool:
    return phone is not None and (phone.role or ROLE_SEND) in SEND_ROLES


def listen_phones(session: Session) -> list[Phone]:
    return list(
        session.scalars(
            select(Phone).where(Phone.role.in_(LISTEN_ROLES)).order_by(Phone.created_at)
        )
    )


def ensure_listen_webhooks(session: Session) -> str:
    """Aplica o webhook em todo telefone que escuta e tem instância."""
    url = webhook_url()
    if not url:
        return "faltam PUBLIC_API_BASE_URL ou EVOLUTION_WEBHOOK_SECRET"
    phones = [phone for phone in listen_phones(session) if phone.evolution_instance]
    if not phones:
        return "nenhum telefone de escuta com instância Evolution"
    ok: list[str] = []
    falhas: list[str] = []
    client = EvolutionClient()
    for phone in phones:
        try:
            client.set_webhook(phone.evolution_instance, url)
            ok.append(phone.evolution_instance)
        except EvolutionUnavailable as exc:
            logger.warning(f"Webhook Evolution falhou ({phone.evolution_instance}): {exc}")
            falhas.append(phone.evolution_instance)
    status = f"webhook ok em {len(ok)} telefone(s)"
    if falhas:
        status += f"; falhou em {', '.join(falhas)}"
    return status
