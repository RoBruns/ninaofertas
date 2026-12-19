"""Origens do espelho: cada telefone de escuta tem a sua lista (ADR-049).

Um telefone com papel `listen` ou `both` escuta os grupos cujo nome está em
`phones.mirror_sources`. Telefones de conta interna alimentam os bots de todas
as contas (como a Nina 1 fazia); os de cliente alimentam só os bots da conta.
O bot pode restringir com `mirror.source_group_names`; vazio = todas as fontes.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from core.mirror_match import nome_na_allowlist, normalizar_nome_grupo
from core.mirror_webhook import LISTEN_ROLES, SEND_ROLES
from core.models import Bot, MirrorInbox, Phone, Tenant

MAX_SOURCES_PER_PHONE = 40


def limpar_nomes(raw: Any, *, limite: int | None = None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    if not isinstance(raw, list):
        return out
    for item in raw:
        name = " ".join(str(item or "").split()).strip()
        if not name or len(name) > 120:
            continue
        key = normalizar_nome_grupo(name)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(name)
        if limite is not None and len(out) >= limite:
            break
    return out


def _tenant_interno(session: Session, tenant_id: UUID | None) -> bool:
    if tenant_id is None:
        return False
    return bool(session.scalar(select(Tenant.is_internal).where(Tenant.id == tenant_id)))


def listen_phones_visiveis(session: Session, owner_id: UUID) -> list[Phone]:
    """Telefones de escuta que alimentam os bots desta conta."""
    internos = select(Tenant.id).where(Tenant.is_internal.is_(True))
    return list(
        session.scalars(
            select(Phone)
            .where(
                Phone.role.in_(LISTEN_ROLES),
                or_(Phone.owner_id == owner_id, Phone.owner_id.in_(internos)),
            )
            .order_by(Phone.created_at)
        )
    )


def nomes_visiveis(session: Session, owner_id: UUID) -> list[str]:
    nomes: list[str] = []
    for phone in listen_phones_visiveis(session, owner_id):
        nomes.extend(phone.mirror_sources or [])
    return limpar_nomes(nomes)


def bot_escuta_origem(
    nome_grupo: str | None, fontes_do_telefone: list[str], bot_subset: list[str] | None
) -> bool:
    if not nome_na_allowlist(nome_grupo, fontes_do_telefone):
        return False
    return not bot_subset or nome_na_allowlist(nome_grupo, bot_subset)

def allowlist_para_bot(bot_subset: list[str] | None, session=None) -> list[str]:
    """Lista efetiva deste bot (ADR-047).

    Vazia = allowlist da plataforma (até 3). Preenchida = só esses canais,
    mesmo que não estejam nos 3. Os outros bots não herdam essa lista.
    """
    if not bot_subset:
        return platform_source_group_names(session)
    from core.mirror_match import normalizar_nome_grupo

    out: list[str] = []
    seen: set[str] = set()
    for raw in bot_subset:
        name = " ".join(str(raw or "").split()).strip()
        if not name or len(name) > 120:
            continue
        key = normalizar_nome_grupo(name)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(name)
    return out

def allowlist_para_bot(
    bot_subset: list[str] | None, session: Session, owner_id: UUID
) -> list[str]:
    """Lista efetiva do bot: a própria ou, vazia, todas as fontes visíveis."""
    proprias = limpar_nomes(list(bot_subset or []))
    return proprias or nomes_visiveis(session, owner_id)

def _subset_do_bot(session, bot_id) -> list[str]:
    from core.bot_settings import BotSettings
    from core.models import Bot

    bot = session.get(Bot, bot_id)
    if bot is None:
        return []
    try:
        return list(BotSettings.model_validate(bot.settings or {}).mirror.source_group_names)
    except Exception:
        return []


def pular_pending_fora_da_allowlist(session, allow: list[str]) -> int:
    """Marca pending cuja origem o bot não escuta.

    Bot com lista própria usa essa lista. Bot sem lista usa `allow`
    (a allowlist da plataforma que acabou de ser salva).
    """
    from core.mirror_match import nome_na_allowlist
    from core.models import MirrorInbox
    from sqlalchemy import select

    pending = list(
        session.scalars(select(MirrorInbox).where(MirrorInbox.status == "pending")).all()
    )
    subsets: dict[object, list[str]] = {}
    n = 0
    for item in pending:
        nome = item.source_group_name or ""
        if item.bot_id not in subsets:
            subsets[item.bot_id] = _subset_do_bot(session, item.bot_id)
        subset = subsets[item.bot_id]
        efetiva = allowlist_para_bot(subset, session) if subset else allow
        if nome_na_allowlist(nome, efetiva):
            continue
        item.status = "skipped"
        item.skip_reason = "origem_fora_allowlist"
        n += 1
    if n:
        session.flush()
    return n


def pular_pending_do_bot(session, bot_id, allow: list[str]) -> int:
    """Tira da fila deste bot o pending de origem que ele deixou de escutar."""
    from core.mirror_match import nome_na_allowlist
    from core.models import MirrorInbox
    from sqlalchemy import select

    pending = list(
        session.scalars(
            select(MirrorInbox).where(
                MirrorInbox.bot_id == bot_id,
                MirrorInbox.status == "pending",
            )
        ).all()
    )
    n = 0
    for item in pending:
        if nome_na_allowlist(item.source_group_name or "", allow):
            continue
        item.status = "skipped"
        item.skip_reason = "origem_fora_allowlist"
        n += 1
    return n


def pular_pending_do_bot(session: Session, bot_id, allow: list[str]) -> int:
    """Tira da fila deste bot o pending de origem que ele deixou de escutar."""
    pending = list(
        session.scalars(
            select(MirrorInbox).where(
                MirrorInbox.bot_id == bot_id,
                MirrorInbox.status == "pending",
            )
        )
    )
    n = _pular(pending, allow)
    if n:
        session.flush()
    return n


def pular_pending_do_telefone(session: Session, phone: Phone) -> int:
    """Tira da fila o pending deste telefone que saiu das fontes ou parou de escutar."""
    pending = list(
        session.scalars(
            select(MirrorInbox).where(
                MirrorInbox.listen_phone_id == phone.id,
                MirrorInbox.status == "pending",
            )
        )
    )
    allow = list(phone.mirror_sources or []) if phone.role in LISTEN_ROLES else []
    n = _pular(pending, allow)
    if n:
        session.flush()
    return n
