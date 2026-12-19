"""Modelos SQLAlchemy 2.0 do schema da aplicação."""

from __future__ import annotations

import builtins
from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID as PythonUUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, INET, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from core import relogio

# Variants apenas para os testes unitários legados em SQLite. No Postgres, os
# tipos nativos abaixo são emitidos sem alteração.
UUID_TYPE = UUID(as_uuid=True).with_variant(String(36), "sqlite")
JSON_TYPE = JSONB().with_variant(JSON(), "sqlite")
CITEXT_TYPE = CITEXT().with_variant(String(), "sqlite")
INET_TYPE = INET().with_variant(String(45), "sqlite")
TIMESTAMPTZ = DateTime(timezone=True)
MONEY = Numeric(14, 2)
PERCENTAGE = Numeric(7, 4)

# Literais SQL/ORM repetidos (Sonar S1192).
PG_GEN_RANDOM_UUID = "gen_random_uuid()"
PG_NOW = "now()"
PG_JSON_EMPTY = "'{}'::jsonb"
PG_STATUS_ACTIVE = "'active'"
PG_STATUS_PENDING = "'pending'"
FK_TENANTS_ID = "tenants.id"
FK_USERS_ID = "users.id"
FK_PLATFORMS_ID = "platforms.id"
FK_PLATFORM_ACCOUNTS_ID = "platform_accounts.id"
FK_NICHES_ID = "niches.id"
FK_PHONES_ID = "phones.id"
FK_BOTS_ID = "bots.id"
FK_GROUPS_ID = "groups.id"
FK_CAMPAIGNS_ID = "campaigns.id"
FK_OFERTAS_ID = "ofertas.id"
FK_TASK_CARDS_ID = "task_cards.id"
ON_DELETE_SET_NULL = "SET NULL"
IX_CREATED_AT_DESC = "created_at DESC"
CASCADE_ALL_DELETE_ORPHAN = "all, delete-orphan"


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    __table_args__ = (CheckConstraint("status IN ('active', 'suspended')", name="ck_tenants_status"),)
    id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID))
    name: Mapped[str] = mapped_column(Text)
    is_internal: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_ACTIVE))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class User(Base):
    __tablename__ = "users"
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    tenant_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID), index=True)
    is_platform_admin: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    tenant: Mapped[Tenant] = relationship(lazy="joined")
    email: Mapped[str] = mapped_column(CITEXT_TYPE, unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    name: Mapped[str | None] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, server_default=text("'admin'"))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    session_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    last_login_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint("interval IN ('month', 'year')", name="ck_plans_interval"),
        CheckConstraint("price >= 0", name="ck_plans_price"),
    )
    id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID))
    code: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(MONEY, server_default=text("0"))
    currency: Mapped[str] = mapped_column(Text, server_default=text("'BRL'"))
    interval: Mapped[str] = mapped_column(Text)
    limits: Mapped[dict[str, int]] = mapped_column(JSON_TYPE, server_default=text(PG_JSON_EMPTY))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Subscription(Base):
    __tablename__ = "subscriptions"
    __table_args__ = (
        CheckConstraint("status IN ('trialing', 'active', 'past_due', 'canceled', 'comp')", name="ck_subscriptions_status"),
        CheckConstraint("interval IN ('month', 'year')", name="ck_subscriptions_interval"),
        CheckConstraint("price >= 0", name="ck_subscriptions_price"),
    )
    id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID))
    tenant_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID), unique=True)
    plan_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey("plans.id"))
    status: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(MONEY)
    interval: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ)
    current_period_start: Mapped[datetime] = mapped_column(TIMESTAMPTZ)
    current_period_end: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    trial_ends_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    canceled_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    provider: Mapped[str | None] = mapped_column(Text)
    provider_ref: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class SubscriptionEvent(Base):
    __tablename__ = "subscription_events"
    __table_args__ = (
        Index("ix_subscription_events_tenant_occurred", "tenant_id", "occurred_at"),
        CheckConstraint("type IN ('created', 'plan_changed', 'price_changed', 'status_changed', 'canceled', 'reactivated')", name="ck_subscription_events_type"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    tenant_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    subscription_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey("subscriptions.id"))
    type: Mapped[str] = mapped_column(Text)
    status_before: Mapped[str | None] = mapped_column(Text)
    status_after: Mapped[str] = mapped_column(Text)
    mrr_before: Mapped[Decimal] = mapped_column(MONEY)
    mrr_after: Mapped[Decimal] = mapped_column(MONEY)
    occurred_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ)
    created_by: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    note: Mapped[str | None] = mapped_column(Text)


class AuditLog(Base):
    tenant_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_tenant_created", "tenant_id", text(IX_CREATED_AT_DESC)),
        Index(
            "ix_audit_logs_entity_created_at", "entity_type", "entity_id", text(IX_CREATED_AT_DESC)
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    entity_type: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    before: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)
    ip: Mapped[str | None] = mapped_column(INET_TYPE)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Platform(Base):
    __tablename__ = "platforms"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    capabilities: Mapped[dict[str, Any]] = mapped_column(
        JSON_TYPE, server_default=text(PG_JSON_EMPTY)
    )


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"
    __table_args__ = (UniqueConstraint("owner_id", "platform_id", "label"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    platform_id: Mapped[int] = mapped_column(Integer, ForeignKey(FK_PLATFORMS_ID))
    label: Mapped[str] = mapped_column(Text)
    external_id: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_ACTIVE))
    config: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, server_default=text(PG_JSON_EMPTY))
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class PlatformCredential(Base):
    __tablename__ = "platform_credentials"
    __table_args__ = (UniqueConstraint("account_id", "kind"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    account_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PLATFORM_ACCOUNTS_ID, ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text)
    ciphertext: Mapped[bytes] = mapped_column()
    key_version: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    fingerprint: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'unknown'"))
    expires_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    last_rotated_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    last_used_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    last_success_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    last_error: Mapped[str | None] = mapped_column(Text)
    last_error_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Phone(Base):
    __tablename__ = "phones"
    __table_args__ = (UniqueConstraint("owner_id", "number"), Index("uq_phones_evolution_instance", "evolution_instance", unique=True, postgresql_where=text("evolution_instance IS NOT NULL")),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    label: Mapped[str] = mapped_column(Text)
    number: Mapped[str | None] = mapped_column(Text)
    instance_token_ciphertext: Mapped[bytes | None] = mapped_column()
    instance_token_fingerprint: Mapped[str | None] = mapped_column(Text)
    instance_token_updated_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    evolution_instance: Mapped[str | None] = mapped_column(Text)
    # Espelho do papel para o código anterior ao 0022; quem decide é `role`.
    is_platform_listen: Mapped[bool] = mapped_column(
        Boolean, server_default=text("false"), default=False
    )
    role: Mapped[str] = mapped_column(Text, server_default=text("'send'"), default="send")
    mirror_sources: Mapped[list[str]] = mapped_column(
        JSON_TYPE, server_default=text("'[]'::jsonb"), default=list
    )
    status: Mapped[str] = mapped_column(Text, server_default=text("'unknown'"))
    last_seen_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Niche(Base):
    __tablename__ = "niches"
    __table_args__ = (UniqueConstraint("owner_id", "slug"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    slug: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)


class Bot(Base):
    __tablename__ = "bots"
    __table_args__ = (UniqueConstraint("owner_id", "slug"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text)
    niche_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_NICHES_ID))
    phone_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_PHONES_ID))
    status: Mapped[str] = mapped_column(Text, server_default=text("'paused'"))
    is_test: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)
    archived_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    test_source_bot_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete=ON_DELETE_SET_NULL)
    )
    settings: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, server_default=text(PG_JSON_EMPTY))
    message_template: Mapped[str | None] = mapped_column(Text)
    last_run_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    last_success_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class BotConfigBackup(Base):
    __tablename__ = "bot_config_backups"
    __table_args__ = (
        Index("ix_bot_config_backups_bot_created", "bot_id", text(IX_CREATED_AT_DESC)),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    bot_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete="CASCADE"))
    settings: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE)
    message_template: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    source_bot_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete=ON_DELETE_SET_NULL)
    )
    created_by: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Group(Base):
    __tablename__ = "groups"
    __table_args__ = (UniqueConstraint("phone_id", "whatsapp_id"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    phone_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_PHONES_ID))
    whatsapp_id: Mapped[str] = mapped_column(Text)
    name: Mapped[str | None] = mapped_column(Text)
    participants: Mapped[int | None] = mapped_column(Integer)
    is_announce: Mapped[bool | None] = mapped_column(Boolean)
    bot_is_admin: Mapped[bool | None] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_ACTIVE))
    discovered_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    last_synced_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)


class BotGroup(Base):
    __tablename__ = "bot_groups"
    bot_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete="CASCADE"), primary_key=True
    )
    group_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_GROUPS_ID, ondelete="CASCADE"), primary_key=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class BotPlatformAccount(Base):
    __tablename__ = "bot_platform_accounts"
    bot_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete="CASCADE"), primary_key=True
    )
    account_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PLATFORM_ACCOUNTS_ID, ondelete="CASCADE"), primary_key=True
    )
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Campaign(Base):
    __tablename__ = "campaigns"
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    name: Mapped[str] = mapped_column(Text)
    channel: Mapped[str | None] = mapped_column(Text)
    external_id: Mapped[str | None] = mapped_column(Text)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    niche_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_NICHES_ID))
    objective: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_ACTIVE))
    started_at: Mapped[date | None] = mapped_column(Date)
    ended_at: Mapped[date | None] = mapped_column(Date)


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"
    __table_args__ = (UniqueConstraint("owner_id", "slug"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    slug: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)


class Expense(Base):
    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="ck_expenses_amount_nonnegative"),
        UniqueConstraint("owner_id", "source", "external_id", name="uq_expenses_source_external"),
        Index("ix_expenses_owner_incurred_on", "owner_id", text("incurred_on DESC")),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    description: Mapped[str] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(MONEY)
    currency: Mapped[str] = mapped_column(Text, server_default=text("'BRL'"))
    incurred_on: Mapped[date] = mapped_column(Date)
    category_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("expense_categories.id"))
    platform_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_PLATFORMS_ID))
    campaign_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_CAMPAIGNS_ID))
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    niche_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_NICHES_ID))
    source: Mapped[str] = mapped_column(Text, server_default=text("'manual'"))
    external_id: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Oferta(Base):
    """Tabela legada: tipos existentes são deliberadamente preservados."""

    __tablename__ = "ofertas"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nome: Mapped[str] = mapped_column(String, nullable=False)
    preco: Mapped[float] = mapped_column(Float, nullable=False)
    preco_anterior: Mapped[float | None] = mapped_column(Float)
    desconto: Mapped[float | None] = mapped_column(Float)
    loja: Mapped[str | None] = mapped_column(String)
    categoria: Mapped[str | None] = mapped_column(String)
    url: Mapped[str | None] = mapped_column(String, unique=True, index=True)
    imagem: Mapped[str | None] = mapped_column(String)
    sku: Mapped[str | None] = mapped_column(String)
    capturado_em: Mapped[datetime | None] = mapped_column(
        DateTime, default=relogio.agora_banco, onupdate=relogio.agora_banco
    )
    platform_account_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PLATFORM_ACCOUNTS_ID)
    )
    envios: Mapped[list[Envio]] = relationship(back_populates="oferta")


class Envio(Base):
    """Tabela legada: tipos existentes são deliberadamente preservados."""

    __tablename__ = "envios"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    oferta_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_OFERTAS_ID))
    enviado_em: Mapped[datetime | None] = mapped_column(DateTime, default=relogio.agora_banco)
    grupo: Mapped[str | None] = mapped_column(String)
    mensagem: Mapped[str | None] = mapped_column(Text)
    preco_enviado: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str | None] = mapped_column(String)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    group_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_GROUPS_ID))
    sub_id: Mapped[str | None] = mapped_column(Text)
    oferta: Mapped[Oferta | None] = relationship(back_populates="envios")


class Click(Base):
    __tablename__ = "clicks"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sub_id: Mapped[str] = mapped_column(Text)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    group_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_GROUPS_ID))
    oferta_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_OFERTAS_ID))
    clicked_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    user_agent: Mapped[str | None] = mapped_column(Text)
    ip_hash: Mapped[str | None] = mapped_column(Text)


class Sale(Base):
    __tablename__ = "sales"
    __table_args__ = (
        UniqueConstraint("owner_id", "platform_id", "external_id", name="uq_sales_platform_external"),
        Index("ix_sales_owner_ordered_at", "owner_id", text("ordered_at DESC")),
        Index("ix_sales_bot_ordered_at", "bot_id", text("ordered_at DESC")),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    account_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PLATFORM_ACCOUNTS_ID)
    )
    platform_id: Mapped[int] = mapped_column(Integer, ForeignKey(FK_PLATFORMS_ID))
    external_id: Mapped[str] = mapped_column(Text)
    sub_id: Mapped[str | None] = mapped_column(Text)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    group_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_GROUPS_ID))
    oferta_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_OFERTAS_ID))
    product_name: Mapped[str | None] = mapped_column(Text)
    quantity: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    gross_amount: Mapped[Decimal] = mapped_column(MONEY)
    commission: Mapped[Decimal] = mapped_column(MONEY, server_default=text("0"))
    commission_rate: Mapped[Decimal | None] = mapped_column(PERCENTAGE)
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_PENDING))
    buyer_hash: Mapped[str | None] = mapped_column(Text)
    ordered_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ)
    confirmed_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    source: Mapped[str] = mapped_column(Text)
    raw: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)
    imported_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class GroupJoin(Base):
    __tablename__ = "group_joins"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    group_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_GROUPS_ID))
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    campaign_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_CAMPAIGNS_ID))
    joined_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ)
    member_hash: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str | None] = mapped_column(Text)


class AutomationRun(Base):
    __tablename__ = "automation_runs"
    __table_args__ = (
        Index("ix_automation_runs_bot_started_at", "bot_id", text("started_at DESC")),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    kind: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    finished_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    offers_found: Mapped[int | None] = mapped_column(Integer)
    offers_sent: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)


class Event(Base):
    tenant_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    __tablename__ = "events"
    __table_args__ = (Index("ix_events_level_created_at", "level", text(IX_CREATED_AT_DESC)), Index("ix_events_tenant_created", "tenant_id", text(IX_CREATED_AT_DESC)))
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    entity_type: Mapped[str | None] = mapped_column(Text)
    entity_id: Mapped[str | None] = mapped_column(Text)
    level: Mapped[str] = mapped_column(Text)
    type: Mapped[str] = mapped_column(Text)
    message: Mapped[str] = mapped_column(Text)
    detail: Mapped[dict[str, Any] | None] = mapped_column(JSON_TYPE)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index(
            "uq_alerts_owner_dedup_active",
            "owner_id",
            "dedup_key",
            unique=True,
            postgresql_where=text("status IN ('open', 'acknowledged')"),
        ),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    type: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    entity_type: Mapped[str | None] = mapped_column(Text)
    entity_id: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    detail: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'open'"))
    first_seen_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    last_seen_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    resolved_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    dedup_key: Mapped[str] = mapped_column(Text)


class Command(Base):
    __tablename__ = "commands"
    __table_args__ = (
        Index(
            "ix_commands_pending",
            "status",
            "created_at",
            postgresql_where=text("status = " + PG_STATUS_PENDING),
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    type: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, server_default=text(PG_JSON_EMPTY))
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_PENDING))
    requested_by: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    picked_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    finished_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    result: Mapped[str | None] = mapped_column(Text)


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"
    __table_args__ = (
        UniqueConstraint(
            "owner_id", "day", "bot_id", "group_id", "platform_id", "account_id", "campaign_id"
        ),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    day: Mapped[date] = mapped_column(Date)
    bot_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_BOTS_ID))
    group_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_GROUPS_ID))
    platform_id: Mapped[int | None] = mapped_column(Integer, ForeignKey(FK_PLATFORMS_ID))
    account_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PLATFORM_ACCOUNTS_ID)
    )
    campaign_id: Mapped[PythonUUID | None] = mapped_column(UUID_TYPE, ForeignKey(FK_CAMPAIGNS_ID))
    sends: Mapped[int | None] = mapped_column(Integer)
    clicks: Mapped[int | None] = mapped_column(Integer)
    orders: Mapped[int | None] = mapped_column(Integer)
    buyers: Mapped[int | None] = mapped_column(Integer)
    joins: Mapped[int | None] = mapped_column(Integer)
    revenue: Mapped[Decimal | None] = mapped_column(MONEY)
    commission: Mapped[Decimal | None] = mapped_column(MONEY)
    spend: Mapped[Decimal | None] = mapped_column(MONEY)
    computed_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class TaskBoard(Base):
    __tablename__ = "task_boards"
    __table_args__ = (
        Index("ix_task_boards_owner_user", "owner_id", "user_id"),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    user_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    name: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    archived_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    lists: Mapped[list[TaskList]] = relationship(
        back_populates="board", cascade=CASCADE_ALL_DELETE_ORPHAN, order_by="TaskList.position"
    )
    labels: Mapped[list[TaskLabel]] = relationship(
        back_populates="board", cascade=CASCADE_ALL_DELETE_ORPHAN, order_by="TaskLabel.name"
    )


class TaskList(Base):
    __tablename__ = "task_lists"
    __table_args__ = (Index("ix_task_lists_board_position", "board_id", "position"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    board_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey("task_boards.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    archived_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    board: Mapped[TaskBoard] = relationship(back_populates="lists")
    cards: Mapped[list[TaskCard]] = relationship(
        back_populates="list", cascade=CASCADE_ALL_DELETE_ORPHAN, order_by="TaskCard.position"
    )


class TaskCard(Base):
    __tablename__ = "task_cards"
    __table_args__ = (
        CheckConstraint(
            "priority IN ('low', 'normal', 'high')", name="ck_task_cards_priority"
        ),
        Index("ix_task_cards_list_position", "list_id", "position"),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    list_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey("task_lists.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    due_on: Mapped[date | None] = mapped_column(Date)
    priority: Mapped[str] = mapped_column(Text, server_default=text("'normal'"))
    archived_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    list: Mapped[TaskList] = relationship(back_populates="cards")
    labels: Mapped[builtins.list[TaskLabel]] = relationship(
        secondary="task_card_labels", back_populates="cards"
    )
    comments: Mapped[builtins.list[TaskComment]] = relationship(
        back_populates="card", cascade=CASCADE_ALL_DELETE_ORPHAN, order_by="TaskComment.created_at"
    )
    checklists: Mapped[builtins.list[TaskChecklist]] = relationship(
        back_populates="card", cascade=CASCADE_ALL_DELETE_ORPHAN, order_by="TaskChecklist.position"
    )


class TaskLabel(Base):
    __tablename__ = "task_labels"
    __table_args__ = (UniqueConstraint("board_id", "name"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    board_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey("task_boards.id", ondelete="CASCADE")
    )
    name: Mapped[str] = mapped_column(Text)
    color: Mapped[str] = mapped_column(Text, server_default=text("'#64748b'"))
    board: Mapped[TaskBoard] = relationship(back_populates="labels")
    cards: Mapped[list[TaskCard]] = relationship(
        secondary="task_card_labels", back_populates="labels"
    )


class TaskCardLabel(Base):
    __tablename__ = "task_card_labels"
    __table_args__ = (UniqueConstraint("card_id", "label_id"),)
    card_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_TASK_CARDS_ID, ondelete="CASCADE"), primary_key=True
    )
    label_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey("task_labels.id", ondelete="CASCADE"), primary_key=True
    )


class TaskComment(Base):
    __tablename__ = "task_comments"
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    card_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_TASK_CARDS_ID, ondelete="CASCADE"), index=True
    )
    author_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_USERS_ID))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    card: Mapped[TaskCard] = relationship(back_populates="comments")


class TaskChecklist(Base):
    __tablename__ = "task_checklists"
    __table_args__ = (Index("ix_task_checklists_card_position", "card_id", "position"),)
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    card_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_TASK_CARDS_ID, ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    card: Mapped[TaskCard] = relationship(back_populates="checklists")
    items: Mapped[list[TaskChecklistItem]] = relationship(
        back_populates="checklist",
        cascade=CASCADE_ALL_DELETE_ORPHAN,
        order_by="TaskChecklistItem.position",
    )


class TaskChecklistItem(Base):
    __tablename__ = "task_checklist_items"
    __table_args__ = (
        Index("ix_task_checklist_items_checklist_position", "checklist_id", "position"),
    )
    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    checklist_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey("task_checklists.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(Text)
    done: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    position: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    checklist: Mapped[TaskChecklist] = relationship(back_populates="items")


class PlatformSetting(Base):
    """Chave/valor JSON da plataforma (ex.: allowlist do espelho)."""

    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[dict[str, Any] | list[Any]] = mapped_column(
        JSON_TYPE, server_default=text(PG_JSON_EMPTY)
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMPTZ, server_default=text(PG_NOW)
    )


class MirrorCapture(Base):
    """Captura neutra no telefone de escuta, antes do fan-out por bot."""

    __tablename__ = "mirror_captures"
    __table_args__ = (
        UniqueConstraint(
            "listen_phone_id", "message_key", name="uq_mirror_captures_phone_key"
        ),
    )

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    listen_phone_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PHONES_ID, ondelete="CASCADE")
    )
    source_whatsapp_id: Mapped[str] = mapped_column(Text)
    source_group_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_key: Mapped[str] = mapped_column(Text)
    body_text: Mapped[str] = mapped_column(Text, server_default=text("''"))
    has_media: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    media_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, server_default=text("'routed'"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class MirrorInbox(Base):
    """Fila por bot: captura da plataforma roteada para um bot inscrito."""

    __tablename__ = "mirror_inbox"
    __table_args__ = (
        UniqueConstraint("bot_id", "message_key", name="uq_mirror_inbox_bot_key"),
        Index(
            "ix_mirror_inbox_pending",
            "status",
            "created_at",
            postgresql_where=text("status = " + PG_STATUS_PENDING),
        ),
    )

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    bot_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete="CASCADE")
    )
    capture_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey("mirror_captures.id", ondelete=ON_DELETE_SET_NULL), nullable=True
    )
    listen_phone_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_PHONES_ID, ondelete="CASCADE")
    )
    source_whatsapp_id: Mapped[str] = mapped_column(Text)
    source_group_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    message_key: Mapped[str] = mapped_column(Text)
    body_text: Mapped[str] = mapped_column(Text, server_default=text("''"))
    has_media: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    media_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, server_default=text(PG_STATUS_PENDING))
    skip_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    processed_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ, nullable=True)


class CouponRadar(Base):
    """Cupons capturados/cadastrados no radar (Nina V3)."""

    __tablename__ = "coupon_radar"
    __table_args__ = (Index("ix_coupon_radar_owner_status", "owner_id", "status"),)

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    code: Mapped[str] = mapped_column(Text)
    store: Mapped[str | None] = mapped_column(Text, nullable=True)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, server_default=text("'ativo'"))
    source_group_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    min_value: Mapped[Decimal] = mapped_column(MONEY, server_default=text("0"))
    validity: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_count: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class VipRequest(Base):
    """Pedidos VIP: desejo de produto + teto de preço."""

    __tablename__ = "vip_requests"
    __table_args__ = (Index("ix_vip_requests_owner_status", "owner_id", "status"),)

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    contact_name: Mapped[str] = mapped_column(Text)
    contact_phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    wish_product: Mapped[str] = mapped_column(Text)
    max_price: Mapped[Decimal] = mapped_column(MONEY)
    status: Mapped[str] = mapped_column(Text, server_default=text("'waiting'"))
    matched_offer_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey(FK_OFERTAS_ID, ondelete=ON_DELETE_SET_NULL), nullable=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class PriceMonitor(Base):
    """Monitor de preço: URL + alvo."""

    __tablename__ = "price_monitors"
    __table_args__ = (Index("ix_price_monitors_owner_status", "owner_id", "status"),)

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    url: Mapped[str] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_price: Mapped[Decimal] = mapped_column(MONEY)
    last_price: Mapped[Decimal | None] = mapped_column(MONEY, nullable=True)
    status: Mapped[str] = mapped_column(Text, server_default=text("'monitorando'"))
    last_checked_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class FeedSource(Base):
    """Fonte de coleta (Promobit/RSS) por tenant — enfileira no mirror_inbox."""

    __tablename__ = "feed_sources"
    __table_args__ = (
        UniqueConstraint("owner_id", "slug"),
        Index("ix_feed_sources_owner_enabled", "owner_id", "enabled"),
    )

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    slug: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)  # promobit | rss
    url: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    last_collected_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ, nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    total_collected: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class ContentBot(Base):
    """Bot de Produção de Conteúdo — gera vídeos a partir da esteira de um bot do Espelho."""

    __tablename__ = "content_bots"
    __table_args__ = (
        UniqueConstraint("owner_id", "slug"),
        Index("ix_content_bots_owner_status", "owner_id", "status"),
    )

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'paused'"))
    source_bot_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete="RESTRICT")
    )
    settings: Mapped[dict[str, Any]] = mapped_column(JSON_TYPE, server_default=text(PG_JSON_EMPTY))
    api_key_ciphertext: Mapped[bytes | None] = mapped_column(nullable=True)
    api_key_fingerprint: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))


class ContentVideoJob(Base):
    """Job assíncrono de geração de vídeo (um produto por ContentBot)."""

    __tablename__ = "content_video_jobs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_content_video_jobs_idempotency"),
        UniqueConstraint("content_bot_id", "product_key", name="uq_content_video_jobs_bot_product"),
        Index("ix_content_video_jobs_bot_status", "content_bot_id", "status", "created_at"),
        Index("ix_content_video_jobs_bot_type", "content_bot_id", "product_type", "created_at"),
        Index("ix_content_video_jobs_owner", "owner_id", "created_at"),
    )

    id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, primary_key=True, server_default=text(PG_GEN_RANDOM_UUID)
    )
    owner_id: Mapped[PythonUUID] = mapped_column(UUID_TYPE, ForeignKey(FK_TENANTS_ID))
    content_bot_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey("content_bots.id", ondelete="CASCADE")
    )
    source_bot_id: Mapped[PythonUUID] = mapped_column(
        UUID_TYPE, ForeignKey(FK_BOTS_ID, ondelete="RESTRICT")
    )
    mirror_inbox_id: Mapped[PythonUUID | None] = mapped_column(
        UUID_TYPE, ForeignKey("mirror_inbox.id", ondelete=ON_DELETE_SET_NULL), nullable=True
    )
    product_key: Mapped[str] = mapped_column(Text)
    product_type: Mapped[str] = mapped_column(Text, server_default=text("''"))
    title: Mapped[str] = mapped_column(Text, server_default=text("''"))
    source_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    prompt_final: Mapped[str] = mapped_column(Text, server_default=text("''"))
    aspect_ratio: Mapped[str] = mapped_column(Text, server_default=text("'9:16'"))
    provider: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(Text)
    external_job_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'queued'"))
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMPTZ, server_default=text(PG_NOW))
    completed_at: Mapped[datetime | None] = mapped_column(TIMESTAMPTZ, nullable=True)
