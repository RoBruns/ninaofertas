"""Papel do telefone (escuta/envio/ambos) e grupos de origem por telefone (ADR-049).

Preserva o comportamento do deploy anterior: a Nina 1 vira `listen` e recebe a
allowlist efetiva da plataforma mais os canais próprios dos bots; bot sem lista
própria passa a ter explicitamente a allowlist da plataforma, porque "lista
vazia" agora significa todas as fontes da conta.
"""

from __future__ import annotations

import json
import os

import sqlalchemy as sa
from alembic import op

revision = "0022_phone_roles"
down_revision = "0021_coupon_radar_fields"
branch_labels = None
depends_on = None

# Cópia congelada de core.mirror_sources.PLATFORM_SOURCE_GROUP_NAMES no deploy
# anterior; a migration não importa código da aplicação.
_PADRAO = (
    "Achadinho da Loe #236",
    "Achadinhos & Ofertas",
    "casa e decorações",
    "Economizei 430",
    "MELHORES OFERTAS",
    "Ofertas da Gio #147",
    "PROMO CASINHA #6",
    "Promos do Dia #259",
    "Criadores e Afiliados Shopee Brasil",
)
_MAX_PLATAFORMA = 3
_MAX_POR_TELEFONE = 40


def _limpar(nomes: list, limite: int | None = None) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in nomes or []:
        nome = " ".join(str(item or "").split()).strip()
        chave = nome.casefold()
        if not nome or len(nome) > 120 or chave in seen:
            continue
        seen.add(chave)
        out.append(nome)
        if limite is not None and len(out) >= limite:
            break
    return out


def _allowlist_efetiva(conn) -> list[str]:
    valor = conn.execute(
        sa.text("SELECT value FROM platform_settings WHERE key = 'mirror_source_group_names'")
    ).scalar()
    if isinstance(valor, str):
        valor = json.loads(valor)
    nomes = _limpar(valor if isinstance(valor, list) else [], _MAX_PLATAFORMA)
    if nomes:
        return nomes
    env = (os.getenv("MIRROR_SOURCE_GROUPS") or "").strip()
    nomes = _limpar([linha.strip() for linha in env.splitlines() if linha.strip()])
    return nomes or list(_PADRAO)


def upgrade() -> None:
    op.execute(
        "ALTER TABLE phones ADD COLUMN IF NOT EXISTS role TEXT NOT NULL DEFAULT 'send'"
    )
    op.execute(
        "ALTER TABLE phones ADD CONSTRAINT ck_phones_role "
        "CHECK (role IN ('listen', 'send', 'both'))"
    )
    op.execute(
        "ALTER TABLE phones ADD COLUMN IF NOT EXISTS "
        "mirror_sources JSONB NOT NULL DEFAULT '[]'::jsonb"
    )
    op.execute("DROP INDEX IF EXISTS uq_phones_one_platform_listen")
    op.execute("UPDATE phones SET role = 'listen' WHERE is_platform_listen")

    conn = op.get_bind()
    plataforma = _allowlist_efetiva(conn)
    bots = conn.execute(sa.text("SELECT id, settings FROM bots")).all()
    proprios: list[str] = []
    for bot_id, settings in bots:
        if isinstance(settings, str):
            settings = json.loads(settings)
        settings = dict(settings or {})
        mirror = dict(settings.get("mirror") or {})
        subset = _limpar(mirror.get("source_group_names") or [])
        if subset:
            proprios.extend(subset)
            continue
        mirror["source_group_names"] = list(plataforma)
        settings["mirror"] = mirror
        conn.execute(
            sa.text("UPDATE bots SET settings = CAST(:s AS JSONB) WHERE id = :id"),
            {"s": json.dumps(settings, ensure_ascii=False), "id": bot_id},
        )

    fontes = _limpar([*plataforma, *proprios], _MAX_POR_TELEFONE)
    conn.execute(
        sa.text(
            "UPDATE phones SET mirror_sources = CAST(:f AS JSONB) WHERE role = 'listen'"
        ),
        {"f": json.dumps(fontes, ensure_ascii=False)},
    )


def downgrade() -> None:
    op.execute("ALTER TABLE phones DROP CONSTRAINT IF EXISTS ck_phones_role")
    op.execute("ALTER TABLE phones DROP COLUMN IF EXISTS mirror_sources")
    op.execute("ALTER TABLE phones DROP COLUMN IF EXISTS role")
