"""In-memory camera and screen snapshot guard for Live Mode.

Enforces:
- Rate limiting (at most 1 frame per `min_interval_s`, or on speech trigger)
- Format validation (JPEG or WebP only, never raw video)
- Resolution capping (`max_dim`) and blur/clarity check
- Strict zero-persistence: frames live only in memory and are discarded after inference.
"""
from __future__ import annotations

import base64
import io
import time
from dataclasses import dataclass

_JPEG_MAGIC = b"\xff\xd8\xff"
_RIFF_MAGIC = b"RIFF"
_WEBP_TAG = b"WEBP"


@dataclass(frozen=True)
class ProcessedFrame:
    """Validated, resized snapshot held transiently in memory."""

    data: bytes
    mime_type: str
    width: int
    height: int
    is_clear: bool
    reason: str = ""


class FrameRateLimiter:
    """Enforces 1-2s minimum interval between snapshots unless speech-triggered."""

    def __init__(self, *, min_interval_s: float = 1.0) -> None:
        self.min_interval_s = max(1.0, float(min_interval_s))
        self._last_accepted_at: float = 0.0

    def allow(self, *, speech_trigger: bool = False, now: float | None = None) -> bool:
        ts = time.monotonic() if now is None else now
        if speech_trigger:
            self._last_accepted_at = ts
            return True
        if self._last_accepted_at == 0.0 or (ts - self._last_accepted_at) >= self.min_interval_s:
            self._last_accepted_at = ts
            return True
        return False


def decode_base64_frame(raw_b64: str) -> tuple[bytes, str]:
    """Decode a base64 or data-URI image payload into raw bytes and MIME type."""
    text = (raw_b64 or "").strip()
    mime_hint = ""
    if text.startswith("data:"):
        header, _, b64_part = text.partition(",")
        mime_hint = header[5:].split(";", 1)[0].strip().lower()
        text = b64_part
    raw = base64.b64decode(text, validate=True)
    mime = detect_image_mime(raw) or mime_hint
    if mime not in {"image/jpeg", "image/webp"}:
        raise ValueError("Only JPEG or WebP snapshots are supported.")
    return raw, mime


def detect_image_mime(data: bytes) -> str:
    """Identify JPEG or WebP from magic bytes."""
    if len(data) >= 3 and data[:3] == _JPEG_MAGIC:
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == _RIFF_MAGIC and data[8:12] == _WEBP_TAG:
        return "image/webp"
    return ""


def validate_and_resize_frame(
    raw_bytes: bytes,
    *,
    max_dim: int = 1024,
    max_bytes: int = 2 * 1024 * 1024,
) -> ProcessedFrame:
    """Validate JPEG/WebP snapshot, check clarity, and cap resolution in memory."""
    if not raw_bytes:
        return ProcessedFrame(
            data=b"",
            mime_type="",
            width=0,
            height=0,
            is_clear=False,
            reason="empty_frame",
        )
    if len(raw_bytes) > max_bytes:
        return ProcessedFrame(
            data=b"",
            mime_type="",
            width=0,
            height=0,
            is_clear=False,
            reason="frame_too_large",
        )

    mime = detect_image_mime(raw_bytes)
    if mime not in {"image/jpeg", "image/webp"}:
        return ProcessedFrame(
            data=b"",
            mime_type="",
            width=0,
            height=0,
            is_clear=False,
            reason="unsupported_format",
        )

    # Use Pillow if available for exact dimension capping and variance-based blur check.
    try:
        from PIL import Image, ImageStat  # type: ignore[import-not-found]

        with Image.open(io.BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width < 64 or height < 64:
                return ProcessedFrame(
                    data=b"",
                    mime_type=mime,
                    width=width,
                    height=height,
                    is_clear=False,
                    reason="frame_too_small",
                )

            # Simple grayscale standard-deviation check to catch completely blank/covered lenses.
            gray = img.convert("L")
            stddev = ImageStat.Stat(gray).stddev[0]
            if stddev < 4.0:
                return ProcessedFrame(
                    data=b"",
                    mime_type=mime,
                    width=width,
                    height=height,
                    is_clear=False,
                    reason="frame_unclear",
                )

            if max(width, height) > max_dim:
                img.thumbnail((max_dim, max_dim))
                width, height = img.size
                out = io.BytesIO()
                fmt = "WEBP" if mime == "image/webp" else "JPEG"
                img.save(out, format=fmt, quality=80)
                processed_bytes = out.getvalue()
            else:
                processed_bytes = raw_bytes

            return ProcessedFrame(
                data=processed_bytes,
                mime_type=mime,
                width=width,
                height=height,
                is_clear=True,
            )
    except ImportError:
        # Pillow not installed: validate magic bytes and size cap cleanly.
        if len(raw_bytes) < 128:
            return ProcessedFrame(
                data=b"",
                mime_type=mime,
                width=0,
                height=0,
                is_clear=False,
                reason="frame_unclear",
            )
        return ProcessedFrame(
            data=raw_bytes,
            mime_type=mime,
            width=0,
            height=0,
            is_clear=True,
        )
    except Exception:
        return ProcessedFrame(
            data=b"",
            mime_type=mime,
            width=0,
            height=0,
            is_clear=False,
            reason="corrupt_frame",
        )
