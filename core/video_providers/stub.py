"""Provedor local para testes — MP4 mínimo sem rede."""

from __future__ import annotations

import uuid
from pathlib import Path

from core.video_providers.base import (
    ProviderError,
    VideoPollResult,
    VideoSubmitRequest,
    VideoSubmitResult,
)

# ftyp+mdat mínimo que players costumam aceitar como "vídeo"
_MINI_MP4 = (
    b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
    b"\x00\x00\x00\x08free"
    b"\x00\x00\x00\x08mdat"
)


class StubVideoProvider:
    name = "stub"
    model = "stub-local"

    def __init__(self, storage_dir: Path | None = None) -> None:
        self._dir = storage_dir or Path("data/content_videos/stub")
        self._dir.mkdir(parents=True, exist_ok=True)

    def submit(self, request: VideoSubmitRequest, *, api_key: str) -> VideoSubmitResult:
        del api_key
        if not request.image_url and not request.image_bytes:
            raise ProviderError("sem_foto_produto")
        job_id = f"stub-{uuid.uuid4().hex[:12]}"
        path = self._dir / f"{job_id}.mp4"
        path.write_bytes(_MINI_MP4)
        # guarda caminho no id para o poll
        return VideoSubmitResult(external_job_id=f"{job_id}|{path}")

    def poll(self, external_job_id: str, *, api_key: str) -> VideoPollResult:
        del api_key
        if "|" not in external_job_id:
            return VideoPollResult(status="failed", error_message="id stub inválido")
        _job, path_s = external_job_id.split("|", 1)
        path = Path(path_s)
        if not path.is_file():
            return VideoPollResult(status="failed", error_message="arquivo stub ausente")
        return VideoPollResult(status="completed", video_url=path.resolve().as_uri())
