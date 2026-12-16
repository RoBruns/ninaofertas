"""Contrato comum de geradores de vídeo (somente modelos free)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class VideoSubmitRequest:
    prompt: str
    aspect_ratio: str  # 9:16 | 1:1 | 16:9
    seconds: int
    image_url: str | None = None  # URL pública ou data-URI/base64 conforme provedor
    image_bytes: bytes | None = None


@dataclass(frozen=True)
class VideoSubmitResult:
    external_job_id: str


@dataclass(frozen=True)
class VideoPollResult:
    status: str  # generating | completed | failed
    video_url: str | None = None
    error_message: str | None = None


class VideoProvider(Protocol):
    name: str
    model: str

    def submit(self, request: VideoSubmitRequest, *, api_key: str) -> VideoSubmitResult: ...

    def poll(self, external_job_id: str, *, api_key: str) -> VideoPollResult: ...


class ProviderError(Exception):
    """Falha do provedor (rede, validação, cobrança)."""

    def __init__(self, message: str, *, billing: bool = False) -> None:
        super().__init__(message)
        self.billing = billing
