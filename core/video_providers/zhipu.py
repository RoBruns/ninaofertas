"""Zhipu BigModel CogVideoX-Flash — API assíncrona gratuita."""

from __future__ import annotations

import base64

import httpx

from core.video_providers.base import (
    ProviderError,
    VideoPollResult,
    VideoSubmitRequest,
    VideoSubmitResult,
)

_BASE = "https://open.bigmodel.cn/api/paas/v4"
_MODEL = "cogvideox-flash"

_SIZE = {
    "9:16": "1080x1920",
    "1:1": "1024x1024",
    "16:9": "1920x1080",
}


class ZhipuVideoProvider:
    name = "zhipu"
    model = _MODEL

    def submit(self, request: VideoSubmitRequest, *, api_key: str) -> VideoSubmitResult:
        if not api_key:
            raise ProviderError("chave Zhipu ausente")
        image_payload: str | None = None
        if request.image_bytes:
            image_payload = base64.b64encode(request.image_bytes).decode("ascii")
        elif request.image_url and request.image_url.startswith("http"):
            image_payload = request.image_url
        if not image_payload:
            raise ProviderError("sem_foto_produto")
        seconds = 5 if request.seconds < 8 else 10
        payload = {
            "model": _MODEL,
            "prompt": request.prompt[:512],
            "image_url": image_payload,
            "size": _SIZE.get(request.aspect_ratio, "1080x1920"),
            "fps": 30,
            "duration": seconds,
        }
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    f"{_BASE}/videos/generations",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise ProviderError(f"rede Zhipu: {exc}") from exc
        if resp.status_code in {401, 402, 403}:
            raise ProviderError(f"Zhipu auth HTTP {resp.status_code}: {resp.text[:300]}", billing=True)
        if resp.status_code >= 400:
            raise ProviderError(f"Zhipu HTTP {resp.status_code}: {resp.text[:500]}")
        data = resp.json() if resp.content else {}
        job_id = str(data.get("id") or data.get("request_id") or "").strip()
        if not job_id:
            raise ProviderError("Zhipu sem id na resposta")
        return VideoSubmitResult(external_job_id=job_id)

    def poll(self, external_job_id: str, *, api_key: str) -> VideoPollResult:
        data = _poll_payload(external_job_id, api_key=api_key)
        status = str(data.get("task_status") or data.get("status") or "").upper()
        if status == "SUCCESS":
            return _poll_success(data)
        if status in {"FAIL", "FAILED", "ERROR"}:
            msg = str(data.get("error") or data.get("message") or "Zhipu FAIL")[:500]
            return VideoPollResult(status="failed", error_message=msg)
        return VideoPollResult(status="generating")


def _poll_payload(external_job_id: str, *, api_key: str) -> dict:
    try:
        with httpx.Client(timeout=45.0) as client:
            resp = client.get(
                f"{_BASE}/async-result/{external_job_id}",
                headers={"Authorization": f"Bearer {api_key}"},
            )
    except httpx.HTTPError as exc:
        raise ProviderError(f"rede Zhipu poll: {exc}") from exc
    if resp.status_code >= 400:
        raise ProviderError(f"Zhipu poll HTTP {resp.status_code}: {resp.text[:400]}")
    return resp.json() if resp.content else {}


def _video_url_from_results(results: object) -> str | None:
    if not isinstance(results, list) or not results:
        return None
    first = results[0]
    if isinstance(first, dict):
        url = first.get("url") or first.get("video_url")
        return str(url) if url else None
    if isinstance(first, str):
        return first
    return None


def _poll_success(data: dict) -> VideoPollResult:
    results = data.get("video_result") or data.get("video_results") or []
    url = _video_url_from_results(results)
    if not url:
        return VideoPollResult(status="failed", error_message="Zhipu SUCCESS sem url")
    return VideoPollResult(status="completed", video_url=url)
