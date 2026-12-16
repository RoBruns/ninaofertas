"""Factory de provedores — só flash gratuito + stub."""

from __future__ import annotations

from core.content_bot_settings import FREE_MODELS, PAID_MODEL_IDS
from core.video_providers.agnes import AgnesVideoProvider
from core.video_providers.base import ProviderError, VideoProvider
from core.video_providers.stub import StubVideoProvider
from core.video_providers.zhipu import ZhipuVideoProvider


def get_provider(provider: str, model: str | None = None) -> VideoProvider:
    name = (provider or "").strip().lower()
    model_id = (model or FREE_MODELS.get(name, "")).strip()
    if model_id in PAID_MODEL_IDS:
        raise ProviderError(f"modelo pago recusado: {model_id}")
    expected = FREE_MODELS.get(name)
    if expected is None:
        raise ProviderError(f"provedor desconhecido: {provider}")
    if model_id and model_id != expected:
        raise ProviderError(f"modelo {model_id} não permitido para {name}; use {expected}")
    if name == "agnes":
        return AgnesVideoProvider()
    if name == "zhipu":
        return ZhipuVideoProvider()
    if name == "stub":
        return StubVideoProvider()
    raise ProviderError(f"provedor desconhecido: {provider}")
