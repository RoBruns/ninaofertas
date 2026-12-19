"""Schemas de telefones conectados a evolution-api."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from core.mirror_sources import MAX_SOURCES_PER_PHONE, limpar_nomes

PhoneState = Literal["connected", "disconnected", "connecting", "banned", "unknown"]
PhoneRole = Literal["listen", "send", "both"]


def _clean_sources(value: list[str] | None) -> list[str] | None:
    if value is None:
        return None
    cleaned = limpar_nomes(value)
    if len(cleaned) > MAX_SOURCES_PER_PHONE:
        raise ValueError(f"No máximo {MAX_SOURCES_PER_PHONE} grupos de origem por telefone")
    return cleaned


def normalize_e164(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if digits.startswith("00"):
        digits = digits[2:]
    if not 8 <= len(digits) <= 15:
        raise ValueError("number deve conter DDI e entre 8 e 15 dígitos")
    return digits


class PhoneCreate(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    number: str | None = None
    evolution_instance: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{1,64}$")
    role: PhoneRole = "send"
    mirror_sources: list[str] = Field(default_factory=list)

    _normalize_number = field_validator("number")(lambda value: normalize_e164(value) if value else None)
    _sources = field_validator("mirror_sources")(_clean_sources)


class PhoneUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=1, max_length=200)
    number: str | None = None
    evolution_instance: str | None = Field(default=None, pattern=r"^[A-Za-z0-9._-]{1,64}$")
    role: PhoneRole | None = None
    mirror_sources: list[str] | None = None

    _normalize_number = field_validator("number")(lambda value: normalize_e164(value) if value else value)
    _sources = field_validator("mirror_sources")(_clean_sources)


class PhoneResponse(BaseModel):
    id: UUID
    label: str
    number: str | None
    has_instance_token: bool
    instance_token_fingerprint: str | None
    evolution_instance: str | None
    role: PhoneRole
    mirror_sources: list[str]
    status: PhoneState
    last_seen_at: datetime | None
    created_at: datetime


class MirrorSourceOption(BaseModel):
    name: str
    phone_id: UUID
    phone_label: str


class QRCodeResponse(BaseModel):
    qrcode_base64: str
    expires_at: datetime


class CommandResponse(BaseModel):
    command_id: int
