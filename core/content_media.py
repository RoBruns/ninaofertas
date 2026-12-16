"""Resolver foto do produto e URL pública temporária para Agnes."""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import time
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

import httpx

from core.link_parser import extrair_links_oferta
from core.mirror_media import imagem_do_link_produto
from core.settings import BASE_DIR

MEDIA_CACHE = BASE_DIR / "data" / "content_media"
_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")


@dataclass
class ProductImage:
    url: str | None = None
    raw: bytes | None = None
    content_type: str = "image/jpeg"

    @property
    def ok(self) -> bool:
        return bool(self.url or self.raw)


def _signing_key() -> bytes:
    raw = (os.getenv("JWT_SECRET") or os.getenv("EVOLUTION_WEBHOOK_SECRET") or "").strip()
    if raw:
        return raw.encode()
    # Local sem env: material derivado do caminho da instalação (não é credencial).
    return hashlib.sha256(f"nina-content-media|{BASE_DIR}".encode()).digest()


def sign_media_token(job_id: UUID, *, ttl_s: int = 3600) -> str:
    exp = int(time.time()) + ttl_s
    payload = f"{job_id}:{exp}"
    sig = hmac.new(_signing_key(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{payload}:{sig}"


def verify_media_token(token: str) -> UUID | None:
    parts = (token or "").split(":")
    if len(parts) != 3:
        return None
    job_s, exp_s, sig = parts
    try:
        exp = int(exp_s)
        job_id = UUID(job_s)
    except (ValueError, TypeError):
        return None
    if exp < int(time.time()):
        return None
    payload = f"{job_s}:{exp_s}"
    expect = hmac.new(_signing_key(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(expect, sig):
        return None
    return job_id


def public_media_url(token: str) -> str | None:
    base = (os.getenv("PUBLIC_API_BASE_URL") or "").rstrip("/")
    if not base:
        return None
    return f"{base}/api/content/media/{token}"


def cache_path(job_id: UUID) -> Path:
    MEDIA_CACHE.mkdir(parents=True, exist_ok=True)
    return MEDIA_CACHE / f"{job_id}.jpg"


def save_image_bytes(job_id: UUID, data: bytes) -> Path:
    path = cache_path(job_id)
    path.write_bytes(data)
    return path


def load_image_bytes(job_id: UUID) -> bytes | None:
    path = cache_path(job_id)
    if path.is_file():
        return path.read_bytes()
    return None


def _bytes_from_data_url_or_b64(raw: str) -> bytes | None:
    texto = (raw or "").strip()
    if not texto:
        return None
    if texto.startswith("data:") and "," in texto:
        texto = texto.split(",", 1)[1]
    try:
        return base64.b64decode(texto, validate=False)
    except Exception:
        return None


def _link_url(link: object) -> str:
    url = getattr(link, "url", None) or str(link)
    return url if isinstance(url, str) else ""


def _cdn_from_offer_links(links: list[object]) -> ProductImage | None:
    for link in links:
        url = _link_url(link)
        if not url.startswith("http"):
            continue
        try:
            img = imagem_do_link_produto(url)
        except Exception:
            img = None
        if isinstance(img, str) and img.startswith("http"):
            return ProductImage(url=img)
    return None


def _from_mirror_media(media_path: str | None, has_media: bool) -> ProductImage | None:
    if not has_media or not media_path:
        return None
    if media_path.startswith("http"):
        return ProductImage(url=media_path)
    raw = _bytes_from_data_url_or_b64(media_path)
    if raw and len(raw) > 100:
        return ProductImage(raw=raw)
    path = Path(media_path)
    if path.is_file():
        return ProductImage(raw=path.read_bytes())
    return None


def _download_explicit_image(links: list[object]) -> ProductImage | None:
    for link in links:
        url = _link_url(link)
        if not any(ext in url.lower() for ext in _IMAGE_EXTS):
            continue
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.get(url)
        except httpx.HTTPError:
            continue
        if resp.status_code == 200 and len(resp.content) > 100:
            return ProductImage(raw=resp.content, url=url)
    return None


def resolver_imagem_produto(
    *,
    body_text: str,
    media_path: str | None,
    has_media: bool,
) -> ProductImage:
    """CDN/og:image do link do anúncio; senão bytes da mídia do espelho."""
    links: list[object] = list(extrair_links_oferta(body_text or ""))
    for candidate in (
        _cdn_from_offer_links(links),
        _from_mirror_media(media_path, has_media),
        _download_explicit_image(links),
    ):
        if candidate is not None:
            return candidate
    return ProductImage()
