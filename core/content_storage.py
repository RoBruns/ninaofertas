"""Armazenamento local de vídeos e pós-processamento (watermark / proporção)."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from uuid import UUID

import httpx

from core.settings import BASE_DIR

logger = logging.getLogger(__name__)

VIDEO_DIR = BASE_DIR / "data" / "content_videos"


def ensure_video_dir() -> Path:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    return VIDEO_DIR


def path_for_job(job_id: UUID) -> Path:
    return ensure_video_dir() / f"{job_id}.mp4"


def download_video(url: str, dest: Path) -> Path:
    ensure_video_dir()
    if url.startswith("file:"):
        src = Path(url.removeprefix("file://"))
        if not src.is_file():
            raise FileNotFoundError(str(src))
        shutil.copyfile(src, dest)
        return dest
    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        resp = client.get(url)
        resp.raise_for_status()
        dest.write_bytes(resp.content)
    return dest


def aplicar_watermark_e_proporcao(
    src: Path,
    dest: Path,
    *,
    watermark: str,
    aspect_ratio: str,
) -> Path:
    """Usa ffmpeg se disponível; senão copia o arquivo."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        logger.warning("ffmpeg ausente — vídeo sem watermark/crop")
        if src.resolve() != dest.resolve():
            shutil.copyfile(src, dest)
        return dest

    vf_parts: list[str] = []
    # Pad/crop leve para 1:1 se necessário; 9:16 e 16:9 costumam vir nativos
    if aspect_ratio == "1:1":
        vf_parts.append(
            "scale='if(gt(iw\\,ih)\\,ih\\,iw)':'if(gt(iw\\,ih)\\,ih\\,iw)':force_original_aspect_ratio=increase,"
            "crop='min(iw\\,ih)':'min(iw\\,ih)'"
        )
    texto = (watermark or "").replace(":", "\\:").replace("'", "\\'")
    if texto:
        vf_parts.append(
            f"drawtext=text='{texto}':fontsize=24:fontcolor=white@0.75:"
            "x=w-tw-24:y=h-th-24:box=1:boxcolor=black@0.35:boxborderw=8"
        )
    cmd = [ffmpeg, "-y", "-i", str(src)]
    if vf_parts:
        cmd += ["-vf", ",".join(vf_parts)]
    cmd += ["-c:a", "copy", "-movflags", "+faststart", str(dest)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=180)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        logger.warning("ffmpeg falhou (%s) — copiando original", exc)
        if src.resolve() != dest.resolve():
            shutil.copyfile(src, dest)
    return dest
