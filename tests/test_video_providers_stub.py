"""Stub de vídeo e registry — sem rede."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from core.content_bot_settings import ContentBotSettings, PAID_MODEL_IDS
from core.video_providers.base import ProviderError, VideoSubmitRequest
from core.video_providers.registry import get_provider
from core.video_providers.stub import StubVideoProvider


def test_stub_gera_mp4_com_imagem(tmp_path) -> None:
    provider = StubVideoProvider(storage_dir=tmp_path)
    submitted = provider.submit(
        VideoSubmitRequest(
            prompt="teste",
            aspect_ratio="9:16",
            seconds=5,
            image_bytes=b"\xff\xd8\xff fakejpeg",
        ),
        api_key="",
    )
    polled = provider.poll(submitted.external_job_id, api_key="")
    assert polled.status == "completed"
    assert polled.video_url is not None
    assert polled.video_url.startswith("file:")


def test_stub_exige_foto() -> None:
    provider = StubVideoProvider()
    request = VideoSubmitRequest(prompt="x", aspect_ratio="1:1", seconds=5)
    with pytest.raises(ProviderError, match="sem_foto_produto"):
        provider.submit(request, api_key="")


def test_registry_recusa_modelo_pago() -> None:
    paid_model = next(iter(PAID_MODEL_IDS))
    with pytest.raises(ProviderError):
        get_provider("agnes", paid_model)


def test_settings_alinha_modelo_free() -> None:
    s = ContentBotSettings(provider="agnes", model="qualquer")
    assert s.model == "agnes-video-2.5-flash"
    with pytest.raises(ValidationError):
        ContentBotSettings(provider="agnes", model="agnes-video-2.5")
