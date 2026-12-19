"""Settings JSON do ContentBot (Produção de Conteúdo)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ProviderName = Literal["agnes", "zhipu", "stub"]
AspectRatio = Literal["9:16", "1:1", "16:9"]

FREE_MODELS: dict[str, str] = {
    "agnes": "agnes-video-2.5-flash",
    "zhipu": "cogvideox-flash",
    "stub": "stub-local",
}

PAID_MODEL_IDS = frozenset(
    {
        "agnes-video-2.5",
        "cogvideox-2",
        "cogvideox-3",
        "gemini-omni-1.2-flash",
    }
)


class ContentBotSettings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    provider: ProviderName = "stub"
    model: str = "stub-local"
    aspect_ratio: AspectRatio = "9:16"
    watermark_text: str = Field(default="", max_length=80)
    base_prompt: str = Field(
        default=(
            "Product showcase video. Keep the exact same product from the reference "
            "image. Slow camera move, clean studio light, no text overlay, no logo change."
        ),
        max_length=2000,
    )
    seconds: int = Field(default=5, ge=4, le=12)

    @field_validator("watermark_text")
    @classmethod
    def strip_watermark(cls, value: str) -> str:
        return " ".join((value or "").split())[:80]

    @model_validator(mode="after")
    def align_free_model(self) -> ContentBotSettings:
        if self.model in PAID_MODEL_IDS:
            raise ValueError("Modelo pago não permitido; use apenas o flash gratuito do provedor")
        expected = FREE_MODELS[self.provider]
        if self.model != expected:
            object.__setattr__(self, "model", expected)
        return self
