"""Schemas da Produção de Conteúdo."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from core.content_bot_settings import ContentBotSettings


class ContentBotCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str = Field(min_length=1, max_length=80)
    source_bot_id: UUID
    settings: ContentBotSettings | None = None

    @field_validator("slug")
    @classmethod
    def slug_ok(cls, value: str) -> str:
        s = value.strip().lower()
        if not s.replace("-", "").replace("_", "").isalnum():
            raise ValueError("slug inválido")
        return s


class ContentBotUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=80)
    source_bot_id: UUID | None = None
    status: Literal["active", "paused"] | None = None
    settings: ContentBotSettings | None = None


class ContentBotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    status: str
    source_bot_id: UUID
    settings: ContentBotSettings
    has_api_key: bool
    api_key_fingerprint: str | None
    created_at: datetime
    updated_at: datetime


class ContentCredentialWrite(BaseModel):
    value: str = Field(min_length=1, max_length=4000)


class ContentJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    content_bot_id: UUID
    source_bot_id: UUID
    product_key: str
    product_type: str
    title: str
    aspect_ratio: str
    provider: str
    model: str
    status: str
    error_message: str | None
    has_video: bool
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None
