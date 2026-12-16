"""Agnes Video 2.5 Flash — API assíncrona (promo Angel User $0/s)."""

from __future__ import annotations

import httpx

from core.video_providers.base import (
    ProviderError,
    VideoPollResult,
    VideoSubmitRequest,
    VideoSubmitResult,
)

_BASE = "https://apihub.agnes-ai.com"
_MODEL = "agnes-video-2.5-flash"
_BILLING_HINTS = (
    "insufficient",
    "balance",
    "payment",
    "billing",
    "quota",
    "credit",
    "angel",
    "trial ended",
    "not free",
    "402",
    "payment required",
)


class AgnesVideoProvider:
    name = "agnes"
    model = _MODEL

    def submit(self, request: VideoSubmitRequest, *, api_key: str) -> VideoSubmitResult:
        if not api_key:
            raise ProviderError("chave Agnes ausente")
        image = (request.image_url or "").strip()
        if not image.startswith("http"):
            raise ProviderError("sem_foto_produto")
        payload = {
            "model": _MODEL,
            "prompt": request.prompt,
            "seconds": str(max(4, min(12, request.seconds))),
            "mode": "keyframe",
            "size": "720P",
            "aspect_ratio": request.aspect_ratio,
            "first_frame": image,
            "n": 1,
        }
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    f"{_BASE}/v1/videos",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ProviderError(f"rede Agnes: {exc}") from exc
        if resp.status_code in {401, 402, 403}:
            raise ProviderError(
                f"Agnes auth/billing HTTP {resp.status_code}: {resp.text[:300]}",
                billing=True,
            )
        if resp.status_code >= 400:
            text = resp.text[:500]
            billing = any(h in text.lower() for h in _BILLING_HINTS)
            raise ProviderError(f"Agnes HTTP {resp.status_code}: {text}", billing=billing)
        data = resp.json() if resp.content else {}
        video_id = str(data.get("video_id") or data.get("id") or "").strip()
        if not video_id:
            raise ProviderError("Agnes sem video_id na resposta")
        return VideoSubmitResult(external_job_id=video_id)

    def poll(self, external_job_id: str, *, api_key: str) -> VideoPollResult:
        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.get(
                    f"{_BASE}/agnesapi",
                    params={"video_id": external_job_id, "model_name": _MODEL},
                    headers={"Authorization": f"Bearer {api_key}"},
                )
        except httpx.HTTPError as exc:
            raise ProviderError(f"rede Agnes poll: {exc}") from exc
        if resp.status_code in {401, 402, 403}:
            raise ProviderError(
                f"Agnes poll auth/billing HTTP {resp.status_code}",
                billing=True,
            )
        if resp.status_code >= 400:
            text = resp.text[:400]
            billing = any(h in text.lower() for h in _BILLING_HINTS)
            raise ProviderError(f"Agnes poll HTTP {resp.status_code}: {text}", billing=billing)
        data = resp.json() if resp.content else {}
        status = str(data.get("status") or "").lower()
        if status in {"completed", "succeeded", "success"}:
            url = data.get("url")
            if not url:
                return VideoPollResult(status="failed", error_message="Agnes completed sem url")
            return VideoPollResult(status="completed", video_url=str(url))
        if status in {"failed", "error", "cancelled"}:
            err = data.get("error")
            msg = str(err) if err else "Agnes failed"
            billing = any(h in msg.lower() for h in _BILLING_HINTS)
            if billing:
                raise ProviderError(msg, billing=True)
            return VideoPollResult(status="failed", error_message=msg[:500])
        return VideoPollResult(status="generating")
